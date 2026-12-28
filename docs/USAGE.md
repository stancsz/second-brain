# Using Second Brain

[Project overview](../README.md) · [Host setup](HOST_SETUP.md) · [Compatibility](COMPATIBILITY.md)

Commands use Python 3.10+ and run from the repository root. The CLI defaults to `~/.secondbrain/`. Set both `--db` and `--bundle` before the subcommand to work on an isolated profile. Use synthetic data when trying an unfamiliar operation.

## Windows isolated recovery

For a long home path, use short paths for **both** the SQLite index and the
canonical Bundle. In a PowerShell session, create a fresh disposable directory
and point both variables into it before running commands.

```powershell
$root = 'C:\tmp' # Replace with an existing writable short path if needed.
if (-not (Test-Path -LiteralPath $root -PathType Container)) { throw 'Choose an existing writable short root.' }
$sandbox = Join-Path $root ('sb-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory -Path $sandbox -ErrorAction Stop | Out-Null
$env:SECONDBRAIN_DB = Join-Path $sandbox 'b.db'
$env:SECONDBRAIN_BUNDLE = Join-Path $sandbox 'okf'
python scripts/brain_cli.py add "Recovery sample" "Synthetic recovery note"
python scripts/brain_cli.py list
python scripts/brain_cli.py search "Recovery sample"
python scripts/bundle.py rebuild $env:SECONDBRAIN_BUNDLE $env:SECONDBRAIN_DB
```

Explicit `--db` and `--bundle` CLI flags override their respective environment
variables, which override the defaults. A custom database normally selects a
sibling Bundle only when no Bundle override is set. Setting the Bundle alone
leaves the database at its configured or default location. For recovery, copy
the intended Bundle into the disposable directory and point both variables at
the copies before rebuilding. Keep the original stores untouched. Close the
PowerShell session afterward to discard these environment overrides.

## Core workflow

```text
Claude / Codex / Gemini / OpenCode / Cline
                 │
        Agent Skill · MCP · CLI
                 │
        OKF Markdown Bundle       ← canonical
          ├── SQLite FTS index    ← rebuildable
          ├── git history         ← bidirectional sync
          └── snapshots           ← one-way restore mirrors
```

Useful commands:

```bash
# Capture and recall
python scripts/brain_cli.py add "Decision" "Use customer-owned storage" --tags decision
python scripts/brain_cli.py search "customer storage"
python scripts/brain_cli.py show <id-or-title>

# Organize and connect
python scripts/brain_cli.py list --collection Decisions --sort updated
python scripts/brain_cli.py relate <from-id> <to-id> --type references
python scripts/brain_cli.py traverse <id> --depth 2

# Recoverable lifecycle
python scripts/brain_cli.py delete <id>
python scripts/brain_cli.py restore <id>
python scripts/brain_cli.py summary
```

Run `python scripts/brain_cli.py --help` for the complete command set, including
point-in-time and affect-aware recall, distillation, archival, and brain merge.

For a content-free install and pairing report, run the read-only doctor:

```bash
python scripts/brain_doctor.py --json
```

It checks the package, MCP protocol, storage surface, journals, and paired
database/Bundle digests without opening a writable database or printing note
contents. Add `--strict` when an uninitialized brain should fail the check.

## MCP

Run the dependency-free stdio server:

```bash
python /absolute/path/to/second-brain/scripts/brain_mcp.py
```

Register that command using your host's MCP configuration shape. The common
payload is:

```json
{
  "mcpServers": {
    "second-brain": {
      "command": "python",
      "args": ["/absolute/path/to/second-brain/scripts/brain_mcp.py"]
    }
  }
}
```

The server and CLI share the same local store. Use `brain_update` with a Concept
ID and replacement body. The call acknowledges the correction after saving
it to the canonical Markdown Bundle. Diagnostics use `stderr`; JSON-RPC uses
`stdout`.

## Obsidian compatibility

Export one Markdown file per Concept:

```bash
python scripts/brain_cli.py export --format markdown --output ./MyVault
```

Import a vault recursively (`.md` and `.markdown`):

```bash
python scripts/brain_cli.py import ./MyVault --merge
```

Repository tests cover YAML frontmatter, CRLF input, recursive folders,
`[[alias|label]]`, heading/block fragments, wikilink/manual-relation coexistence,
and OKF manual-relation rebuild. Nested relative note paths (including
`.markdown`) are preserved through the namespaced `sb_obsidian_path` extension.
This is **level-2-format progress**, not a native Obsidian plugin or live
two-way sync. Unknown top-level YAML blocks are preserved through the
namespaced `sb_obsidian_frontmatter` extension, but the importer does not
interpret every YAML type and path-qualified links are not resolved by
basename. Keep that limitation in mind before pointing it at a heavily
customized vault.

Attachments are deliberately opt-in and remain outside the canonical memory
model. To mirror non-Markdown files from an existing vault during export:

```bash
python scripts/brain_cli.py export --format markdown --output ./MyVault \
  --attachments-from ./OriginalVault
```

The mirror rejects symlinks and conflicting destination files; it is not a
cross-device attachment sync protocol.

## Git sync

The OKF Bundle is the bidirectional synchronization spine:

```bash
python scripts/brain_cli.py sync [--remote <git-remote>]
python scripts/sync.py ~/.secondbrain/okf <git-remote> ~/.secondbrain/brain.db
```

Sync exports files, commits, pulls with rebase, parks conflicting Markdown as
`*.conflict.md`, pushes, then rebuilds SQLite. The generated Bundle `.gitignore`
blocks key, database, environment-secret, and local pair-state patterns from
staging. If a pull or rebuild is interrupted, the sync journal makes the Bundle
authoritative on retry; it never exports the stale pre-pull database over newer
Markdown.

## Backups: local, S3/GCS/Azure/R2/B2, Postgres, Supabase

Backups are immutable, content-addressed snapshots. They are deliberately
one-way mirrors, not a concurrent-edit protocol.

Local reference backend:

```bash
python scripts/brain_cli.py backup --backend local --store ./backups \
  --bundle ~/.secondbrain/okf
python scripts/storage_cli.py push --backend local \
  --store ./backups --bundle ~/.secondbrain/okf
python scripts/storage_cli.py pull --backend local \
  --store ./backups --dest ./restored-okf
python scripts/bundle.py rebuild ./restored-okf ./restored-brain.db
```

Manage the optional encryption key through the main CLI:

`key init` refuses to overwrite an existing key file.

```bash
python scripts/brain_cli.py key status
python scripts/brain_cli.py key init
```

For a restored brain that should become a normal paired working store, open it
through the coordinator once (this writes the local pair receipt):

```bash
python scripts/brain_cli.py --db ./restored-brain.db \
  --bundle ./restored-okf stats
```

The low-level `bundle.py rebuild` command remains useful for disposable
projections, but it intentionally does not claim ownership of a user's paired
working store.

Any configured [rclone](https://rclone.org/) remote uses the same verified
snapshot format. This covers S3, GCS, Azure Blob, Cloudflare R2, Backblaze B2,
MinIO, Wasabi, and many other providers without putting credentials on this
CLI's command line:

```bash
python scripts/storage_cli.py push --backend rclone \
  --remote s3:my-bucket/second-brain --bundle ~/.secondbrain/okf
```

PostgreSQL and Supabase use an optional lazy adapter:

```bash
pip install "psycopg[binary]"
export SECONDBRAIN_POSTGRES_DSN='postgresql://...'
python scripts/storage_cli.py push --backend postgres \
  --bundle ~/.secondbrain/okf
```

Supabase is PostgreSQL here: pass its database connection string through a named
environment variable with `--dsn-env SUPABASE_DB_URL`. See the compatibility matrix for live provider evidence. Exact guarantees and restore behaviour are in
[references/storage.md](../references/storage.md).

For the complete publication and qualification gates, see the
[public release checklist](RELEASE_CHECKLIST.md).

## Security before remote sync

The local database and ordinary Markdown exports are plaintext. Optional Fernet
encryption protects Concepts tagged `private` or `psych`, plus `Episode` and
`RelationshipModel` types, when a key is configured:

```bash
pip install cryptography
python scripts/crypto.py init
export SECONDBRAIN_REQUIRE_ENCRYPTION=1
```

Set `SECONDBRAIN_REQUIRE_ENCRYPTION=1` **before any remote export or snapshot**.
Without strict mode and without a configured key, the legacy export path warns
but can still write sensitive Concepts as plaintext. Remote snapshots preserve
Bundle bytes; they do not add encryption themselves. As defense in depth, the
rclone and PostgreSQL/Supabase backends inspect the verified snapshot and refuse
recognized plaintext private Concepts before any remote I/O. A deliberately
dangerous `--allow-plaintext-private` override exists for exceptional migrations.

Read [SECURITY.md](../SECURITY.md) and the [threat model](THREAT_MODEL.md) before
using psychological or third-party personal data. Never sync `secret.key`.
