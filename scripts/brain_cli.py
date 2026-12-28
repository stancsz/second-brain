#!/usr/bin/env python3
"""CLI for SecondBrain. Each subcommand maps to one /brain-* command.

Usage:
  python brain_cli.py add "Title" "Content" --collection Work --tags ai,rag --source URL
  python brain_cli.py search "query" --collection Work --limit 10
  python brain_cli.py show <id-or-title>
  python brain_cli.py update <id> --content "..." --tags a,b
  python brain_cli.py delete <id> [--hard]
  python brain_cli.py restore <id>
  python brain_cli.py list [--collection C] [--tag T] [--limit N] [--sort updated|created|title]
  python brain_cli.py collections
  python brain_cli.py tags [--sort usage|alpha] [--limit N]
  python brain_cli.py relate <from> <to> --type expands --strength 0.8
  python brain_cli.py related <id> [--source manual|wikilink|all]
  python brain_cli.py traverse <id> [--depth 2] [--limit 20]
  python brain_cli.py export [--collection C] [--format json|markdown|csv] [--output PATH] [--attachments-from VAULT]
  python brain_cli.py import <path> [--merge|--replace]
  python brain_cli.py stats [--collection C]
  python brain_cli.py summary [--cold-days 180]
  python brain_cli.py distill --output <path> [--tag T] [--collection C] [--query Q] [--activate]
  python brain_cli.py archive --output <path> [--older-than-days 180] [--dry-run]
  python brain_cli.py merge-brain --from <path>

Output is human-readable. Put the global option before a read command for
machine output, for example: ``brain_cli.py --json search "query"``.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from brain import SecondBrain
from store import (
    canonical_mutation,
    canonical_replacement_guard,
    open_brain,
    recover_if_dirty,
    resolve_bundle_path,
    resolve_db_path,
    replace_canonical,
)

# Windows consoles default to cp1252; emojis break. Reconfigure if possible.
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except (AttributeError, OSError):
    pass


def _short(s, n=120):
    s = " ".join((s or "").split())
    return s[:n] + ("..." if len(s) > n else "")


def _parse_affect_arg(raw):
    """Parse the --affect JSON string. "" / None → None (clear/omit). A non-empty
    value must be a JSON object; on bad input, exit with an actionable message
    instead of a stack trace."""
    if not raw:
        return None
    try:
        val = json.loads(raw)
    except json.JSONDecodeError as ex:
        sys.exit('--affect must be valid JSON, e.g. '
                 '\'{"emotion":"grief","valence":-0.8,"intensity":0.9}\' '
                 f'(got: {ex})')
    if not isinstance(val, dict):
        sys.exit('--affect must be a JSON object of affect dimensions '
                 '(valence/arousal/emotion/intensity)')
    return val


def _fmt_concept_line(i, d, id_ref=None):
    tags = f" [{', '.join(d['tags'])}]" if d["tags"] else ""
    coll = f" [{d['collection']}]" if d["collection"] else ""
    return (f"{i}. {d['title']}{coll}{tags}\n"
            f"   \"{_short(d['content'])}\"\n   {id_ref or d['id'][:8]}")


def _fmt_concept_lines(brain, concepts, separator="\n\n"):
    """Render Concepts with database-wide unique, actionable ID prefixes."""
    return separator.join(
        _fmt_concept_line(i + 1, concept, brain.short_id(concept["id"]))
        for i, concept in enumerate(concepts)
    )


def main():
    p = argparse.ArgumentParser(prog="brain")
    p.add_argument("--db", default=None, help="working SQLite index (default: SECONDBRAIN_DB or ~/.secondbrain/brain.db)")
    p.add_argument("--bundle", default=None, help="canonical OKF Bundle (default: SECONDBRAIN_BUNDLE, ~/.secondbrain/okf, or a custom-db sibling)")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    sub = p.add_subparsers(dest="cmd", required=True)

    sync_parser = sub.add_parser("sync", help="synchronize the OKF Bundle with Git")
    sync_parser.add_argument("--remote", help="Git remote URL")
    backup_parser = sub.add_parser("backup", help="push a verified immutable Bundle snapshot")
    backup_parser.add_argument("--backend", choices=("local", "rclone", "postgres"), required=True)
    backup_parser.add_argument("--bundle", required=True, help="OKF Bundle directory")
    backup_parser.add_argument("--store")
    backup_parser.add_argument("--remote")
    backup_parser.add_argument("--rclone")
    backup_parser.add_argument("--dsn-env")
    backup_parser.add_argument("--table")
    backup_parser.add_argument("--allow-plaintext-private", action="store_true")
    key_parser = sub.add_parser("key", help="manage encryption key")
    key_sub = key_parser.add_subparsers(dest="key_command", required=True)
    key_sub.add_parser("init", help="create an encryption key")
    key_sub.add_parser("status", help="show encryption readiness")

    a = sub.add_parser("add"); a.add_argument("title"); a.add_argument("content", nargs="?")
    a.add_argument("--content-file", help="read content from this file (avoids shell escaping for long content)")
    a.add_argument("--collection"); a.add_argument("--tags"); a.add_argument("--source", action="append")
    a.add_argument("--subject", help="sb_subject: the Bundle path this memory is about (e.g. /people/rox.md). Defaults to /people/self.md.")
    a.add_argument("--affect", help='sb_affect as JSON, e.g. \'{"emotion":"grief","valence":-0.8,"arousal":0.3,"intensity":0.9}\' (any subset of dims)')
    a.add_argument("--valid-from", help="sb_valid_from: ISO date this fact became true (e.g. 2024-01-15)")
    a.add_argument("--valid-to", help="sb_valid_to: ISO date this fact stopped being true (open if omitted)")
    a.add_argument("--supersedes", help="sb_supersedes: id of the Concept this fact replaces")

    s = sub.add_parser("search"); s.add_argument("query")
    s.add_argument("--collection"); s.add_argument("--tag"); s.add_argument("--limit", type=int, default=10)

    sh = sub.add_parser("show"); sh.add_argument("ident")

    rs_sub = sub.add_parser("recall-subject")
    rs_sub.add_argument("subject", help="the subject path (e.g. /people/rox.md) or display name (e.g. rox)")
    rs_sub.add_argument("--limit", type=int, default=50)

    rec = sub.add_parser("recall", help="point-in-time recall: return facts valid at a given date")
    rec.add_argument("--as-of", required=True, metavar="DATE",
                     help="ISO date (e.g. 2023-06-01) — return only facts whose validity window contains this date")
    rec.add_argument("query", nargs="?", default=None, help="optional FTS query to narrow results")
    rec.add_argument("--collection", help="restrict to one collection")
    rec.add_argument("--limit", type=int, default=50)

    ra = sub.add_parser("recall-affect", help="recall memories by structured affect (emotion / valence / arousal / intensity)")
    ra.add_argument("--emotion", help="exact emotion label (case-insensitive), e.g. grief")
    ra.add_argument("--min-valence", type=float); ra.add_argument("--max-valence", type=float)
    ra.add_argument("--min-arousal", type=float); ra.add_argument("--max-arousal", type=float)
    ra.add_argument("--min-intensity", type=float)
    ra.add_argument("--limit", type=int, default=50)

    u = sub.add_parser("update"); u.add_argument("id")
    u.add_argument("--title"); u.add_argument("--content"); u.add_argument("--tags"); u.add_argument("--collection")
    u.add_argument("--content-file", help="read content from this UTF-8 file")
    u.add_argument("--subject", help='set sb_subject (pass "" to clear, back to /people/self.md)')
    u.add_argument("--affect", help='set sb_affect JSON (pass "" to clear)')
    u.add_argument("--valid-from", help='set sb_valid_from ISO date (pass "" to clear)')
    u.add_argument("--valid-to", help='set sb_valid_to ISO date (pass "" to clear)')
    u.add_argument("--supersedes", help='set sb_supersedes id (pass "" to clear)')

    d = sub.add_parser("delete"); d.add_argument("id"); d.add_argument("--hard", action="store_true")
    r = sub.add_parser("restore"); r.add_argument("id")

    l = sub.add_parser("list")
    l.add_argument("--collection"); l.add_argument("--tag"); l.add_argument("--limit", type=int, default=20)
    l.add_argument("--offset", type=int, default=0); l.add_argument("--sort", default="updated")

    sub.add_parser("collections")
    t = sub.add_parser("tags"); t.add_argument("--sort", default="usage"); t.add_argument("--limit", type=int)

    rel = sub.add_parser("relate"); rel.add_argument("from_id"); rel.add_argument("to_id")
    rel.add_argument("--type", default="related"); rel.add_argument("--strength", type=float, default=0.5)

    rd = sub.add_parser("related"); rd.add_argument("id")
    rd.add_argument("--source", default="all"); rd.add_argument("--limit", type=int, default=20)

    tr = sub.add_parser("traverse"); tr.add_argument("id")
    tr.add_argument("--depth", type=int, default=2); tr.add_argument("--limit", type=int, default=20)

    e = sub.add_parser("export")
    e.add_argument("--collection"); e.add_argument("--format", default="json"); e.add_argument("--output")
    e.add_argument("--attachments-from", help="copy non-Markdown files from an existing vault during Markdown export")

    im = sub.add_parser("import"); im.add_argument("path")
    im.add_argument("--merge", action="store_true"); im.add_argument("--replace", action="store_true")

    st = sub.add_parser("stats"); st.add_argument("--collection")

    sm = sub.add_parser("summary")
    sm.add_argument("--cold-days", type=int, default=180,
                    help="threshold (days) for a concept to count as 'cold'")

    di = sub.add_parser("distill")
    di.add_argument("--output", required=True, help="path for the new distilled brain.db")
    di.add_argument("--tag", action="append", help="concept must have this tag (repeatable)")
    di.add_argument("--collection", help="concept must be in this collection")
    di.add_argument("--query", help="FTS query the concept must match")
    di.add_argument("--since", help="concept updated_at >= this ISO date")
    di.add_argument("--until", help="concept updated_at <= this ISO date")
    di.add_argument("--include-related-depth", type=int, default=0,
                    help="expand matches by N hops via the relations graph")
    di.add_argument("--activate", action="store_true",
                    help="after writing, rename current brain.db to .bak-TIMESTAMP "
                         "and rename the new file to brain.db")

    ar = sub.add_parser("archive")
    ar.add_argument("--output", required=True, help="path for the archive brain.db")
    ar.add_argument("--older-than-days", type=int, default=180,
                    help="archive concepts untouched for at least N days (default 180)")
    ar.add_argument("--before", help="archive concepts with updated_at <= this ISO date")
    ar.add_argument("--tag", action="append", help="archive concepts with this tag (repeatable)")
    ar.add_argument("--collection", help="archive concepts in this collection")
    ar.add_argument("--dry-run", action="store_true", help="show counts without writing")

    mb = sub.add_parser("merge-brain")
    mb.add_argument("--from", dest="source", required=True,
                    help="path to a brain.db whose concepts will be merged into the working brain")

    args = p.parse_args()
    if args.cmd == "sync":
        db_path = resolve_db_path(args.db)
        bundle_path = resolve_bundle_path(db_path, args.bundle)
        command = [sys.executable, str(Path(__file__).with_name("sync.py")),
                   str(bundle_path)]
        command.extend([args.remote or "", db_path])
        return subprocess.run(command).returncode
    if args.cmd == "backup":
        command = [sys.executable, str(Path(__file__).with_name("storage_cli.py")), "push",
                   "--backend", args.backend, "--bundle", args.bundle]
        for option in ("store", "remote", "rclone", "dsn_env", "table"):
            value = getattr(args, option)
            if value is not None:
                command.extend(["--" + option.replace("_", "-"), value])
        if args.allow_plaintext_private:
            command.append("--allow-plaintext-private")
        return subprocess.run(command).returncode
    if args.cmd == "key":
        crypto = Path(__file__).with_name("crypto.py")
        if args.key_command == "init":
            return subprocess.run([sys.executable, str(crypto), "init"]).returncode
        import crypto as crypto_module
        backend = "cryptography.fernet" if crypto_module.backend_available() else "unavailable"
        print(f"backend={backend}")
        print(f"key_present={str(crypto_module.key_available()).lower()}")
        strict = os.environ.get("SECONDBRAIN_REQUIRE_ENCRYPTION", "").lower() in ("1", "true", "yes", "on")
        print(f"strict_mode={str(strict).lower()}")
        return 0

    try:
        b = open_brain(args.db, args.bundle)
        recover_if_dirty(b, args.bundle)
    except ValueError as ex:
        if args.json:
            print(json.dumps({"error": str(ex)}, ensure_ascii=False, indent=2))
        else:
            print(f"❌ {ex}", file=sys.stderr)
        return 1

    def out(obj, human):
        if args.json:
            print(json.dumps(obj, ensure_ascii=False, indent=2, default=str))
        else:
            print(human)

    try:
        if args.cmd == "add":
            if args.content is not None and args.content_file:
                sys.exit("add accepts either positional content or --content-file, not both")
            if args.content_file:
                content = Path(args.content_file).read_text(encoding="utf-8")
            else:
                if args.content is None:
                    sys.exit("âŒ add needs either a content argument or --content-file")
                content = args.content
            tags = [x.strip() for x in (args.tags or "").split(",") if x.strip()]
            affect = _parse_affect_arg(args.affect)
            with canonical_mutation(b, args.bundle):
                dr = b.add(args.title, content, args.collection, tags, args.source or [],
                           sb_subject=args.subject, sb_affect=affect,
                           sb_valid_from=args.valid_from, sb_valid_to=args.valid_to,
                           sb_supersedes=args.supersedes)
                links = b.related(dr["id"], source="wikilink")
                msg = f"âœ… Saved \"{dr['title']}\"  {dr['id'][:8]}"
                if links:
                    msg += "\n   â†’ linked: " + ", ".join(x["title"] for x in links)
                pend = [pl for pl in b.con.execute(
                    "SELECT target_title FROM pending_links WHERE from_id=?", (dr["id"],))]
                if pend:
                    msg += "\n   â³ pending: " + ", ".join(x[0] for x in pend)
            out(dr, msg)

        elif args.cmd == "search":
            exact_id = b.con.execute(
                "SELECT id FROM concepts WHERE id = ? AND deleted_at IS NULL",
                (args.query,),
            ).fetchone()
            id_prefix = (re.fullmatch(r"[0-9a-fA-F]{8,}", args.query) is not None
                         or exact_id is not None)
            if exact_id or id_prefix:
                rows = (b.con.execute(
                    "SELECT id FROM concepts WHERE id LIKE ? AND deleted_at IS NULL ORDER BY id",
                    (args.query + "%",),
                ).fetchall() if id_prefix else [exact_id])
                matches = [b.get(row[0]) for row in rows]
                matches = [item for item in matches if item is not None]
                if len(matches) > 1:
                    human = (f"⚠️ {len(matches)} concepts match ID prefix '{args.query}':\n\n" +
                             _fmt_concept_lines(b, matches) +
                             "\n\nRe-run with one of the shown IDs to pick one.")
                    res = matches
                else:
                    res = matches
                    human = (f"📚 {len(res)} results\n\n" + _fmt_concept_lines(b, res)
                             if res else "No results. Try broader terms or check the collection/tag filter.")
                out(res, human)
            else:
                res = b.search(args.query, args.collection, args.tag, args.limit)
                human = f"📚 {len(res)} results\n\n" + _fmt_concept_lines(b, res) if res \
                    else "No results. Try broader terms or check the collection/tag filter."
                out(res, human)

        elif args.cmd == "recall-subject":
            # Accept either a full path (/people/rox.md) or a display name
            # (e.g. "rox"). If the input doesn't start with '/', try to
            # resolve via the subjects table.
            sub_in = args.subject
            if not sub_in.startswith("/"):
                match = b.con.execute(
                    "SELECT sb_id FROM subjects WHERE slug = ? OR display_name = ?",
                    (sub_in.lower(), sub_in),
                ).fetchone()
                if match:
                    sub_in = match["sb_id"]
            res = b.subject_subgraph(sub_in)[:args.limit]
            if not res:
                # Maybe the user is asking for the "self" default
                if sub_in in ("self", "me"):
                    sub_in = b.DEFAULT_SUBJECT_PATH
                    res = b.subject_subgraph(sub_in)[:args.limit]
            human = (f"🧠 subject sub-graph: {sub_in} ({len(res)} concepts)\n\n" +
                     _fmt_concept_lines(b, res)
                     ) if res else f"No concepts for subject '{sub_in}'."
            out({"subject": sub_in, "concepts": res}, human)

        elif args.cmd == "recall":
            res = b.recall_as_of(args.as_of, query=args.query,
                                 collection=args.collection, limit=args.limit)
            header = f"⏳ as-of {args.as_of}"
            if args.query:
                header += f"  query={args.query!r}"
            human = (f"{header}  ({len(res)} concepts)\n\n" +
                     _fmt_concept_lines(b, res)
                     ) if res else f"No concepts valid at {args.as_of}."
            out({"as_of": args.as_of, "query": args.query, "concepts": res}, human)

        elif args.cmd == "recall-affect":
            res = b.recall_by_affect(
                emotion=args.emotion,
                min_valence=args.min_valence, max_valence=args.max_valence,
                min_arousal=args.min_arousal, max_arousal=args.max_arousal,
                min_intensity=args.min_intensity, limit=args.limit)
            filt = {k: v for k, v in {
                "emotion": args.emotion, "min_valence": args.min_valence,
                "max_valence": args.max_valence, "min_arousal": args.min_arousal,
                "max_arousal": args.max_arousal, "min_intensity": args.min_intensity,
            }.items() if v is not None}
            human = (f"🎭 affect recall {filt} ({len(res)} concepts)\n\n" +
                     _fmt_concept_lines(b, res)
                     ) if res else f"No concepts match affect filter {filt or '(none)'}."
            out({"filters": filt, "concepts": res}, human)

        elif args.cmd == "show":
            matches = [b.get(args.ident)] if b.get(args.ident) else b.get_by_title(args.ident)
            matches = [m for m in matches if m]
            if not matches:
                out(None, f"No live concept matches '{args.ident}'.")
            elif len(matches) > 1:
                human = f"âš ï¸ {len(matches)} concepts match '{args.ident}':\n\n" + \
                    _fmt_concept_lines(b, matches) + \
                    "\n\nRe-run with one of the shown IDs to pick one."
                out(matches, human)
            else:
                dd = matches[0]
                rels = b.related(dd["id"])
                human = (f"# {dd['title']}\n"
                         f"Collection: {dd['collection'] or '(none)'}   Tags: {', '.join(dd['tags']) or 'â€”'}\n"
                         f"Sources: {', '.join(dd['sources']) or 'â€”'}\n"
                         f"Updated: {dd['updated_at']}   ID: {dd['id']}\n\n{dd['content']}\n")
                aff = b.affect(dd["id"])
                if aff:
                    dims = ", ".join(f"{k}={v}" for k, v in aff.items() if v is not None)
                    human += f"\nðŸŽ­ Affect: {dims}"
                val = b.validity(dd["id"])
                if val:
                    window = f"{val.get('valid_from') or '(creation)'} .. {val.get('valid_to') or 'present'}"
                    human += f"\nâ³ Valid: {window}"
                    if val.get("supersedes"):
                        human += f"  (supersedes {val['supersedes'][:8]})"
                if rels:
                    human += "\nðŸ”— Relations:\n" + "\n".join(
                        f"   [{r['dir']}|{r['relation_type']}|{r['source']}] {r['title']} ({r['id'][:8]})"
                        for r in rels)
                out(dd, human)

        elif args.cmd == "update":
            if args.content is not None and args.content_file:
                sys.exit("update accepts either --content or --content-file, not both")
            content = (Path(args.content_file).read_text(encoding="utf-8")
                       if args.content_file else args.content)
            tags = [x.strip() for x in args.tags.split(",")] if args.tags is not None else None
            kw = {}
            if args.subject is not None:
                kw["sb_subject"] = args.subject or None  # "" clears → default self
            if args.affect is not None:
                kw["sb_affect"] = _parse_affect_arg(args.affect)
            if args.valid_from is not None:
                kw["sb_valid_from"] = args.valid_from or None
            if args.valid_to is not None:
                kw["sb_valid_to"] = args.valid_to or None
            if args.supersedes is not None:
                kw["sb_supersedes"] = args.supersedes or None
            with canonical_mutation(b, args.bundle):
                dr = b.update(args.id, args.title, content, tags, args.collection, **kw)
            out(dr, f"âœ… Updated {args.id[:8]}" if dr else f"No live concept {args.id[:8]}")

        elif args.cmd == "delete":
            with canonical_mutation(b, args.bundle):
                ok = b.delete(args.id, args.hard)
            kind = "hard-deleted (permanent)" if args.hard else "soft-deleted (recover with restore)"
            out({"ok": ok}, f"{'ðŸ—‘ï¸ ' + kind if ok else 'Nothing to delete'}: {args.id[:8]}")

        elif args.cmd == "restore":
            with canonical_mutation(b, args.bundle):
                ok = b.restore(args.id)
            out({"ok": ok}, f"â™»ï¸ Restored {args.id[:8]}" if ok else f"Nothing to restore: {args.id[:8]}")

        elif args.cmd == "list":
            res = b.list(args.collection, args.tag, args.limit, args.offset, args.sort)
            human = _fmt_concept_lines(b, res) or "Empty."
            out(res, human)

        elif args.cmd == "collections":
            cs = b.collections()
            human = f"ðŸ“‚ Collections ({len(cs)})\n\n" + "\n".join(
                f"{c['name']:<14} â€” {c['n']} concepts" for c in cs)
            out(cs, human)

        elif args.cmd == "tags":
            ts = b.tags(args.sort, args.limit)
            human = "\n".join(f"{t['name']:<20} Ã—{t['n']}" for t in ts) or "No tags."
            out(ts, human)

        elif args.cmd == "relate":
            try:
                with canonical_mutation(b, args.bundle):
                    rid = b.relate(args.from_id, args.to_id, args.type, args.strength)
                out({"id": rid}, f"ðŸ”— {args.from_id[:8]} â€”{args.type}â†’ {args.to_id[:8]}")
            except ValueError as ex:
                out({"error": str(ex)}, f"âŒ {ex}")

        elif args.cmd == "related":
            rs = b.related(args.id, args.limit, args.source)
            human = "\n".join(
                f"[{r['dir']}|{r['relation_type']}|{r['source']}] {r['title']} ({r['id'][:8]})"
                for r in rs) or "No relations."
            out(rs, human)

        elif args.cmd == "traverse":
            ns = b.traverse(args.id, args.depth, args.limit)
            human = "\n".join(f"hop {n['hop']}: {n['title']} ({n['id'][:8]})" for n in ns) or "No reachable nodes."
            out(ns, human)

        elif args.cmd == "export":
            if args.format == "markdown" and args.output:
                try:
                    res = b.export_vault(args.output, args.collection, args.attachments_from)
                except Exception as ex:
                    out({"error": str(ex)}, f"âŒ {ex}")
                    sys.exit(1)
                suffix = f" plus {res['attachments']} attachments" if res.get("attachments") else ""
                print(f"ðŸ’¾ Exported {res['concepts']} notes{suffix} â†’ {res['path']}/")
            else:
                data = b.export(args.collection, args.format)
                if args.output:
                    Path(args.output).write_text(data, encoding="utf-8")
                    print(f"ðŸ’¾ Exported to {args.output}")
                else:
                    print(data)

        elif args.cmd == "import":
            mode = "replace" if args.replace else "merge"
            with canonical_mutation(b, args.bundle):
                res = b.import_(args.path, mode)
            out(res, f"ðŸ“¥ Imported: {res['added']} added, {res['skipped']} skipped ({mode})")

        elif args.cmd == "stats":
            s = b.stats(args.collection)
            top_tags = ", ".join(t["name"] + "Ã—" + str(t["n"]) for t in s["tags"]) or "none"
            colls = ", ".join(c["name"] + "(" + str(c["n"]) + ")" for c in s["collections"])
            human = (f"ðŸ“Š SecondBrain\n\n"
                     f"Concepts: {s['concepts']} ({s['uncollected']} uncollected, "
                     f"{s['soft_deleted']} soft-deleted)\n"
                     f"Relations: {sum(s['relations'].values())} "
                     f"({', '.join(str(k) + ': ' + str(v) for k, v in s['relations'].items()) or 'none'})\n"
                     f"Pending links: {s['pending_links']}\n"
                     f"Top tags: {top_tags}\n"
                     f"Collections: {colls}")
            if s["concepts"] == 0:
                human += (
                    '\n\nGet started: brain add "Project idea" "What I want to remember"'
                    '\nThen find it: brain search "Project idea".'
                )
            out(s, human)

        elif args.cmd == "summary":
            s = b.summary(cold_threshold_days=args.cold_days)
            d = s["concepts"]
            rels = s["relations"]
            rec_lines = []
            if s["recommendation"] == "archive":
                rec_lines = [
                    "",
                    "ðŸ’¡ Recommendation: archive",
                    f"   You have {d['cold']} cold concepts (untouched "
                    f"{d['cold_threshold_days']}+ days, {d['cold']*100//max(d['alive'],1)}% of total).",
                    "   Run: brain archive --output ~/.secondbrain/archive-$(date +%F).db",
                ]
            elif s["recommendation"] == "archive-then-distill":
                rec_lines = [
                    "",
                    "ðŸ’¡ Recommendation: archive then distill",
                    f"   Brain is {s['size_human']} with {d['cold']} cold concepts. "
                    "Archive first, then distill a focused working copy.",
                ]
            human = (
                f"ðŸ§  SecondBrain summary\n\n"
                f"  Path:     {s['db_path']}\n"
                f"  Size:     {s['size_human']}\n"
                f"  Concepts:  {d['alive']:,} alive   {d['cold']:,} cold ({d['cold_threshold_days']}d+)   "
                f"{d['soft_deleted']:,} soft-deleted\n"
                f"  Relations: {sum(rels.values()):,} total   "
                f"({', '.join(f'{k}Ã—{v}' for k, v in rels.items()) or 'none'})\n"
                f"  Pending:  {s['pending_links']:,} unresolved wikilinks"
            ) + "\n".join(rec_lines)
            if d["alive"] == 0:
                human += (
                    '\n\nGet started: brain add "Project idea" "What I want to remember"'
                    '\nThen find it: brain search "Project idea".'
                )
            out(s, human)

        elif args.cmd == "distill":
            tags = args.tag or []
            try:
                res = b.distill(args.output, tags=tags or None,
                                collection=args.collection, query=args.query,
                                since=args.since, until=args.until,
                                include_related_depth=args.include_related_depth)
            except (ValueError, FileExistsError) as ex:
                out({"error": str(ex)}, f"âŒ {ex}")
                sys.exit(1)
            if res["concepts"] == 0:
                out(res, f"âš  No concepts matched. Nothing written to {res['path']}.")
                sys.exit(0)

            if args.activate:
                working = b.db_path.resolve()
                new_path = Path(args.output).resolve()
                if new_path == working:
                    sys.exit("âŒ --output is the same as the working brain; refusing to swap.")
                if new_path.parent != working.parent:
                    target = working.parent / new_path.name
                    if target.exists():
                        sys.exit(f"âŒ {target} already exists; pick a different --output.")
                    os.replace(new_path, target)
                    new_path = target

                ts = datetime.now().strftime("%Y%m%dT%H%M%S%f")
                backup = working.with_suffix(f".db.bak-{ts}")
                # Mark and lock the Bundle before the first database rename. A
                # crash can no longer expose a clean-looking old Bundle beside
                # a newly activated database.
                with canonical_replacement_guard(working, args.bundle):
                    b.checkpoint_and_close()
                    os.replace(working, backup)
                    try:
                        os.replace(new_path, working)
                    except BaseException:
                        if not working.exists() and backup.exists():
                            os.replace(backup, working)
                        raise
                    activated = SecondBrain(working)
                    try:
                        replace_canonical(activated, args.bundle)
                    finally:
                        activated.close()
                human = (
                    f"âœ¨ Distilled {res['concepts']:,} concepts â†’ {working}\n"
                    f"   tags:        {res['tags']:,}\n"
                    f"   relations:   {res['relations']:,}\n"
                    f"   pending:     {res['pending_links']:,}\n"
                    f"   old brain â†’  {backup}\n"
                    f"   new working: {working}\n"
                    f"   old brain is now a point-in-time backup; restore with `cp {backup} {working}`"
                )
                out({"distill": res, "backup": str(backup), "activated": str(working)}, human)
                sys.exit(0)

            human = (
                f"âœ¨ Distilled {res['concepts']:,} concepts â†’ {args.output}\n"
                f"   tags:      {res['tags']:,}\n"
                f"   relations: {res['relations']:,}\n"
                f"   pending:   {res['pending_links']:,}\n"
                f"\n   (working brain untouched. Use --activate to swap.)"
            )
            out(res, human)

        elif args.cmd == "archive":
            tags = args.tag or []
            try:
                if args.dry_run:
                    res = b.archive(args.output, older_than_days=args.older_than_days,
                                    before_date=args.before, tags=tags or None,
                                    collection=args.collection, dry_run=True)
                else:
                    archive_path = Path(args.output)
                    archive_existed = archive_path.exists()
                    try:
                        with canonical_mutation(b, args.bundle):
                            res = b.archive(
                                args.output,
                                older_than_days=args.older_than_days,
                                before_date=args.before,
                                tags=tags or None,
                                collection=args.collection,
                                dry_run=False,
                            )
                    except BaseException:
                        # A failed write-through rolls the source rows back, so
                        # remove only an archive this invocation created. This
                        # keeps the command atomic across its external output.
                        if not archive_existed:
                            for suffix in ("", "-wal", "-shm", "-journal"):
                                try:
                                    Path(str(archive_path) + suffix).unlink()
                                except FileNotFoundError:
                                    pass
                        raise
            except (ValueError, FileExistsError) as ex:
                out({"error": str(ex)}, f"âŒ {ex}")
                sys.exit(1)
            if args.dry_run:
                human = (
                    f"ðŸ” Dry run â€” no files written\n"
                    f"   would archive:  {res['would_archive']:,} concepts (criterion: {res['criterion']})\n"
                    f"   would remain:   {res['would_remain']:,} concepts\n"
                    f"   target file:    {res['path']}"
                )
            elif res["archived"] == 0:
                human = f"âš  No concepts matched ({res['criterion']}). Nothing archived."
            else:
                human = (
                    f"ðŸ—„ï¸  Archived {res['archived']:,} concepts â†’ {res['path']}\n"
                    f"   criterion:   {res['criterion']}\n"
                    f"   relations:   {res['archived_relations']:,} archived with their concepts\n"
                    f"   remaining:   {res['remaining']:,} concepts in working brain\n"
                    f"   new size:    {res['size_remaining_human']}\n"
                    f"\n   to bring a concept back: brain merge-brain --from {res['path']}"
                )
            out(res, human)

        elif args.cmd == "merge-brain":
            try:
                with canonical_mutation(b, args.bundle):
                    res = b.merge_brain(args.source)
            except FileNotFoundError as ex:
                out({"error": str(ex)}, f"âŒ {ex}")
                sys.exit(1)
            human = (
                f"ðŸ”€ Merged from {res['source_path']}\n"
                f"   concepts added:        {res['concepts_added']:,}  "
                f"(skipped: {res['concepts_skipped']:,} already present)\n"
                f"   tag links added:      {res['tag_links_added']:,}\n"
                f"   relations added:      {res['relations_added']:,}\n"
                f"   pending links added:  {res['pending_links_added']:,}\n"
                f"\n   wikilinks re-derived for new concepts; cross-refs auto-resolved."
            )
            out(res, human)

    except ValueError as ex:
        # Actionable validation errors (e.g. a malformed --valid-from / --valid-to
        # ISO date) surface as a clean one-line message, never a stack trace.
        # (Generalizing this boundary to every bad-input path is gap G28.)
        msg = str(ex)
        if args.json:
            print(json.dumps({"error": msg}, ensure_ascii=False, indent=2))
        else:
            print(f"❌ {msg}", file=sys.stderr)
        sys.exit(1)
    finally:
        b.close()


if __name__ == "__main__":
    raise SystemExit(main())

