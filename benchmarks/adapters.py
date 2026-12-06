"""Small adapters to the products' public local interfaces."""

import json
import os
from pathlib import Path
from queue import Empty, Queue
import shutil
import subprocess
import sys
from threading import Thread


ROOT = Path(__file__).resolve().parents[1]
PROJECT = "benchmark"
TIMEOUT = 60


def clean_environment():
    prefixes = ("BASIC_MEMORY_", "ENGRAM_", "SECONDBRAIN_")
    return {key: value for key, value in os.environ.items()
            if not key.upper().startswith(prefixes)}


def command(args, env, cwd):
    completed = subprocess.run(args, cwd=cwd, env=env, check=False,
                               capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=TIMEOUT)
    if completed.returncode:
        raise RuntimeError(f"{Path(args[0]).name} exited {completed.returncode}: "
                           f"{(completed.stderr or completed.stdout)[-800:]}")
    return completed.stdout


class MCP:
    def __init__(self, args, env, cwd):
        self.stderr = (cwd / "mcp-stderr.log").open("w+", encoding="utf-8")
        try:
            self.process = subprocess.Popen(
                args, env=env, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=self.stderr, text=True, encoding="utf-8", errors="replace", bufsize=1,
            )
        except BaseException:
            self.stderr.close()
            raise
        self.number = 0
        self.inbox = Queue()
        Thread(target=self.read, daemon=True).start()
        try:
            self.request("initialize", {"protocolVersion": "2024-11-05",
                         "capabilities": {}, "clientInfo": {"name": PROJECT, "version": "1"}})
            self.send({"method": "notifications/initialized"})
            self.tools = {tool["name"]: tool for tool in self.request("tools/list", {})["tools"]}
        except BaseException:
            self.close()
            raise

    def read(self):
        for line in self.process.stdout:
            try:
                self.inbox.put(json.loads(line))
            except json.JSONDecodeError:
                self.inbox.put(RuntimeError("MCP stdout contains non-JSON"))
        self.inbox.put(RuntimeError("MCP server closed stdout"))

    def send(self, message):
        self.process.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
        self.process.stdin.flush()

    def request(self, method, params):
        self.number += 1
        self.send({"id": self.number, "method": method, "params": params})
        while True:
            try:
                reply = self.inbox.get(timeout=TIMEOUT)
            except Empty as exc:
                raise TimeoutError(f"MCP {method} exceeded {TIMEOUT} seconds") from exc
            if isinstance(reply, Exception):
                self.stderr.seek(0, os.SEEK_END)
                end = self.stderr.tell()
                self.stderr.seek(max(0, end - 800))
                raise RuntimeError(f"{reply} {self.stderr.read()}") from reply
            if reply.get("id") == self.number:
                if "error" in reply:
                    raise RuntimeError(f"MCP {method}: {reply['error']}")
                return reply["result"]

    def tool(self, name, /, **arguments):
        reply = self.request("tools/call", {"name": name, "arguments": arguments})
        blocks = [item["text"] for item in reply.get("content", []) if item["type"] == "text"]
        if reply.get("isError"):
            raise RuntimeError(f"{name}: {' '.join(blocks)}")
        if len(blocks) != 1:
            raise RuntimeError(f"{name}: expected one result text block")
        try:
            return json.loads(blocks[0])
        except json.JSONDecodeError:
            return blocks[0]

    def close(self):
        try:
            self.process.stdin.close()
            self.process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        finally:
            self.process.stdout.close()
            self.stderr.close()


class Local:
    def __init__(self, directory):
        self.directory = directory
        directory.mkdir(parents=True, exist_ok=True)
        self.env = clean_environment()
        # Isolate accidental writes to unconfigured home paths too.
        home = directory / "home"
        home.mkdir(exist_ok=True)
        self.env.update(HOME=str(home), USERPROFILE=str(home), PYTHONUTF8="1")
        self.ids = {}
        self.mcp = None

    def connect(self, args):
        self.mcp = MCP(args, self.env, self.directory)

    def run(self, *args):
        return command(list(args), self.env, self.directory)

    def close(self):
        if self.mcp:
            self.mcp.close()
            self.mcp = None


class SecondBrain(Local):
    def __init__(self, directory):
        super().__init__(directory)
        self.db = directory / "index.db"
        self.bundle = directory / "notes"
        self.env.update(SECONDBRAIN_DB=str(self.db), SECONDBRAIN_BUNDLE=str(self.bundle))
        self.cli = [sys.executable, str(ROOT / "scripts/brain_cli.py"), "--json"]
        self.server = [sys.executable, str(ROOT / "scripts/brain_mcp.py")]
        self.connect(self.server)

    def add(self, note):
        result = self.mcp.tool("brain_add", title=note.title, content=note.body,
                               sources=[note.source] if note.source else [])
        self.ids[note.title] = result["id"]

    def update(self, note):
        self.run(*self.cli, "update", self.ids[note.title], "--content", note.body)

    def search(self, query):
        hits = self.mcp.tool("brain_search", query=query, limit=5)
        results = [self.mcp.tool("brain_show", ident=hit["id"]) for hit in hits]
        return [{"title": result["title"], "body": result["content"],
                 "native_sources": result["sources"]} for result in results]

    def restore(self, directory):
        bundle = directory / "notes"
        shutil.copytree(self.bundle, bundle)
        restored = SecondBrain(directory)
        try:
            # CLI open rebuilds the missing projection and records its pairing.
            restored.run(*restored.cli, "stats")
        except BaseException:
            restored.close()
            raise
        return restored


class BasicMemory(Local):
    version = "1.0.0"

    def __init__(self, directory):
        super().__init__(directory)
        self.vault = directory / "vault"
        self.vault.mkdir(exist_ok=True)
        self.env.update(BASIC_MEMORY_CONFIG_DIR=str(directory / "config"),
                        BASIC_MEMORY_SEMANTIC_EMBEDDING_PROVIDER="fastembed",
                        BASIC_MEMORY_RERANKER_ENABLED="false")
        uvx = shutil.which("uvx")
        if not uvx:
            raise RuntimeError("uvx is required for the Basic Memory adapter")
        self.connect([uvx, "--quiet", "--python", "3.12", "--from",
                      f"basic-memory=={self.version}", "basic-memory", "mcp"])
        try:
            self.mcp.tool("bm_project", command="create", name=PROJECT, path=str(self.vault),
                          set_default=True, output_format="json")
        except BaseException:
            self.close()
            raise

    def add(self, note):
        self.save(note, False)

    def update(self, note):
        self.save(note, True)

    def save(self, note, overwrite):
        identifier = note.title.replace(" ", "-") + ".md"
        self.mcp.tool("bm_write", identifier=identifier, title=note.title,
                      content=note.body, overwrite=overwrite, project=PROJECT,
                      output_format="json")

    def search(self, query):
        hits = self.mcp.tool("bm_search", query=query, project=PROJECT,
                             mode="hybrid", page_size=5, output_format="json")["results"]
        results = []
        for hit in hits:
            note = self.mcp.tool("bm_read", identifier=hit["file_path"], project=PROJECT,
                                 output_format="json")
            results.append({"title": hit["title"], "body": note["content"]})
        return results

    def restore(self, directory):
        shutil.copytree(self.vault, directory / "vault")
        return BasicMemory(directory)


class Engram(Local):
    def __init__(self, directory, executable):
        super().__init__(directory)
        self.executable = executable
        self.env.update(ENGRAM_DATA_DIR=str(directory / "data"), ENGRAM_PROJECT=PROJECT,
                        ENGRAM_CLOUD_AUTOSYNC="0")
        self.run(executable, "init", PROJECT)
        self.connect([executable, "mcp", "--project", PROJECT])

    def add(self, note):
        self.mcp.tool("mem_save", title=note.title, content=note.body, project=PROJECT,
                      type="decision", topic_key=note.title.replace(" ", "/"))

    def update(self, note):
        # Reusing an explicit topic key overwrites the same logical observation.
        self.add(note)

    def search(self, query):
        result = self.mcp.tool("mem_search", query=query, project=PROJECT, limit=5,
                               match_mode="any", response_format="compact")
        if "results" not in result and "No memories found" not in result.get("result", ""):
            raise RuntimeError(f"Unknown Engram search response: {str(result)[:250]}")
        results = []
        for hit in result.get("results", [])[:5]:
            note = self.mcp.tool("mem_get_observation", id=hit["id"])["result"]
            _, separator, body = note.partition("\n")
            body, footer, _ = body.rpartition("\nSession: ")
            if not separator or not footer:
                raise RuntimeError(f"Unknown Engram read response: {note[:250]}")
            results.append({"title": hit["title"], "body": body})
        return results

    def restore(self, directory):
        export = self.directory / "engram-export.json"
        self.run(self.executable, "export", str(export), "--project", PROJECT)
        restored = Engram(directory, self.executable)
        try:
            restored.close()
            restored.run(self.executable, "import", str(export))
            restored.connect([self.executable, "mcp", "--project", PROJECT])
        except BaseException:
            restored.close()
            raise
        return restored


class MarkdownVault(Local):
    def __init__(self, directory):
        super().__init__(directory)
        self.vault = directory / "vault"
        self.vault.mkdir(exist_ok=True)

    def add(self, note):
        (self.vault / (note.title + ".md")).write_text(note.body + "\n", encoding="utf-8")

    update = add

    def search(self, query):
        service = query.split()[0]
        # A shell search for the named service over an ordinary Obsidian-compatible vault.
        return [{"title": path.stem, "body": path.read_text(encoding="utf-8")}
                for path in sorted(self.vault.glob(service + " *.md"))[:5]]

    def restore(self, directory):
        shutil.copytree(self.vault, directory / "vault")
        return MarkdownVault(directory)
