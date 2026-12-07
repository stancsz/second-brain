# Public release checklist

Use the local and publication checks for every versioned release. Record host,
provider, and adoption evidence separately. A release can retain its beta
scope while production qualification remains open.

## 1. Local source gate

- [ ] `python scripts/validate_skill.py .`
- [ ] `python scripts/run_corpus.py`
- [ ] `python scripts/ship_gate.py`
- [ ] `uvx --from skills-ref agentskills validate .`
- [ ] `git diff --check`
- [ ] No secrets, real notes, provider credentials, or user-owned config files
      are staged.
- [ ] `opencode.jsonc` is intentionally handled; it is user-owned in this
      working tree and must not be staged without explicit approval.

## 2. Package and host evidence

For each host, record the exact version, operating system, commit/tag, and a
synthetic token. Never use a real memory or transcript.

- [ ] Claude Code: skill discovery and fresh-session save/search.
- [ ] Codex: skill discovery and fresh-session save/search.
- [ ] Gemini CLI: skill discovery and fresh-session save/search.
- [ ] OpenCode: skill discovery and fresh-session save/search.
- [ ] Cline: skill discovery and fresh-session save/search.
- [ ] MCP `initialize`, `tools/list`, `brain_add`, and `brain_search` pass where
      the host supports MCP.
- [ ] `python scripts/brain_doctor.py --json` output is attached without note
      content.

Registration-parser or server-health output is useful evidence, but it is not a
model-backed fresh-session handshake.

## 3. Obsidian evidence

- [ ] Import a consented synthetic vault with nested Markdown, aliases,
      heading/block fragments, Unicode, properties, and attachments.
- [ ] Export and rebuild; compare the documented preservation policy.
- [ ] Record unsupported YAML semantics, attachment behavior, and conflict
      limitations.
- [ ] Do not call this native plugin or live two-way sync unless an actual
      maintained Obsidian integration has been exercised.

## 4. Storage evidence

For each provider family, use a synthetic encrypted Bundle and record the
provider, client/runtime version, region or endpoint class, date, and hashes.

- [ ] Local snapshot push/list/pull/rebuild.
- [ ] S3-compatible object store (AWS S3, R2, MinIO, B2, or Wasabi).
- [ ] Google Cloud Storage.
- [ ] PostgreSQL.
- [ ] Supabase Postgres or Storage.
- [ ] Simulate projection loss by moving the SQLite index to a recoverable
      sibling; restore the Bundle with the safe restore helper (`--force` when
      its destination exists), then rebuild into a new index. The restore
      primitive validates before swapping and preserves the old target (see
      [THREAT_MODEL.md](./THREAT_MODEL.md)).
- [ ] Compare the restored Bundle and rebuilt logical projection hashes.
- [ ] Verify plaintext-private refusal and key recovery/rotation behavior.

The generic rclone adapter is broad compatibility, not provider certification.
Do not publish provider logos as “supported” until the corresponding live drill
is recorded.

## 5. GitHub publication

- [ ] Match the Python package version, changelog, and intended tag. Agree on
      the public beta or production scope before drafting the notes.
- [ ] Run the local source gate and `python examples/recover_decision.py` on
      the exact PR candidate. Check both README renders and replay any cited
      benchmark receipts. Record observed host and provider results separately.
- [ ] Merge to `main` through the reviewed PR. Fetch `origin/main` and verify
      the exact merged commit and its tested tree.
- [ ] Build `second-brain-v<VERSION>.tar.gz` with `git archive` at the merged
      SHA and a `second-brain-v<VERSION>/` prefix. Extract it in a fresh
      directory, then build the wheel with `python -m pip wheel --no-deps`.
      Keep all outputs outside the checkout.
- [ ] Run the recovery example from the extracted source. Install the wheel
      in a new virtual environment, verify the package version and exercise
      the installed `brain` CLI against synthetic data. Generate
      `SHA256SUMS` for the archive and wheel.
- [ ] Create an annotated version tag on the verified merge commit. Push only
      that tag and check its peeled remote SHA. GitHub Actions does not publish
      the release.
- [ ] Create a GitHub draft with `gh release create --draft --verify-tag`
      and attach the source archive, wheel and `SHA256SUMS`. Include upgrade
      instructions, measured changes, gaps and links to the evidence. Verify
      the draft attachments and tag before publishing as Latest.
- [ ] Download the published assets into a clean directory, match the downloaded
      bytes against `SHA256SUMS`, then repeat the source demo and installed CLI
      check. Verify the canonical Issues board and both feedback entry points.

## 6. Adoption and SaaS proof

- [ ] Observe five fresh external installs.
- [ ] Publish one content-free continuity/restore case study.
- [ ] Recruit three paid setup pilots before building a broad hosted control
      plane.
- [ ] Keep the MIT core, file format, local engine, CLI, MCP, Obsidian exchange,
      encryption, and storage connectors usable without the hosted service.
- [ ] Charge for BYOC operations: fleet health, scheduled backups, restore
      drills, RBAC/audit, SSO/SCIM, SLA, support, and managed upgrades.

See [PROJECT_REVIEW.md](./PROJECT_REVIEW.md) for the current scorecard and
[OPEN_SOURCE_SAAS.md](./OPEN_SOURCE_SAAS.md) for the commercial boundary.

## Upgrade and rollback

1. Stop agents and hooks using the profile. Record the installed version and
   its profile paths. Back up the complete Markdown Bundle and its paired
   database together while idle, including any SQLite sidecars. Keep any
   encryption key in its existing secure backup. See the
   [verified snapshot guide](../references/storage.md).
2. Install the new wheel in a new virtual environment or unpack the new
   source alongside the old install. Use `--db` and `--bundle` to point
   the new tool at a disposable copy first. Run the recovery example, then
   check a known Concept's ID, content and source in that copy.
3. Point the agent at the new install only after the copy passes. To roll
   back, stop consumers, keep the upgraded files, and reopen a separate copy
   of the pre-upgrade pair with the previous version. Confirm the original
   Concept and repoint the host to that verified profile. Review any later
   edits before importing them into the rolled-back store.
