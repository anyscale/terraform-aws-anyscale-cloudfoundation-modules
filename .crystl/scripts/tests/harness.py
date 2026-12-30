"""A scratch checkout with stand-in crystl and gh, for the end-to-end tests.

Nothing here reaches the network or a real Crystl. Each Court is a temporary
git checkout holding a copy of the script, with a shell `crystl` and `gh` on
PATH that answer from files it writes. Every stand-in writes down its own pid
so a test can check nothing it started is still running afterwards.
"""
import importlib.util
import json
import os
import queue
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(os.path.dirname(HERE), "court-watch.py")
PYTHON = "/usr/bin/python3" if os.path.exists("/usr/bin/python3") else sys.executable

SPEC = importlib.util.spec_from_file_location("court_watch", SCRIPT)
cw = importlib.util.module_from_spec(SPEC)
sys.modules["court_watch"] = cw
SPEC.loader.exec_module(cw)

GEM, HAND = "GEM-0001", "SHARD-HAND"

CRYSTL = """#!/bin/sh
data="$COURT_TEST_DATA"
echo "$$" >> "$data/pids"
case "$1" in
  gems) cat "$data/gems.json" ;;
  shards) cat "$data/shards.json" ;;
  pending) cat "$data/pending.json" ;;
  askuser) cat "$data/askuser.json" ;;
  events)
    if [ -f "$data/events.jsonl" ]; then
      cat "$data/events.jsonl"
      while kill -0 "$PPID" 2>/dev/null; do sleep 1; done
    fi ;;
  *) exit 2 ;;
esac
"""

GH = """#!/bin/sh
data="$COURT_TEST_DATA"
echo "$$" >> "$data/pids"
case "$1 $2" in
  "api graphql") cat "$data/github.json" ;;
  "api repos/"*) echo '[{"workflow_runs": []}]' ;;
  "workflow list") echo '[]' ;;
  "run list")
    shift 2
    while [ $# -gt 0 ]; do
      case "$1" in --workflow) wf="$2"; shift 2 ;; *) shift ;; esac
    done
    if [ -f "$data/runs-$wf.json" ]; then cat "$data/runs-$wf.json"; else echo '[]'; fi ;;
  *) exit 2 ;;
esac
"""

SLOW_GH = """#!/bin/sh
data="$COURT_TEST_DATA"
echo "$$" >> "$data/pids"
case "$1 $2" in
  "api graphql")
    echo started > "$data/gh-started"
    sleep 5
    echo done > "$data/gh-done"
    cat "$data/github.json" ;;
  "api repos/"*) echo '[{"workflow_runs": []}]' ;;
  "run list") echo '[]' ;;
  *) exit 2 ;;
esac
"""


def shard(name="worker-1", **change):
    row = {"id": name.upper(), "name": name, "agentStatus": "working",
           "awaitingInput": False, "agentProcessGone": False,
           "hero": {"avatarId": "builder"}, "lead": {"id": HAND},
           "isolated": True}
    row.update(change)
    return row


def hand(**change):
    row = {"id": HAND, "name": "hand-1", "isCourtHand": True, "isolated": False,
           "agentStatus": "working", "awaitingInput": False,
           "agentProcessGone": False, "hero": {"avatarId": "hand",
                                               "role": "Court Hand"}}
    row.update(change)
    return row


def page(prs=(), tags=("v0.1.0",), conflicts=()):
    """One `gh api graphql --slurp` page: the repository as GitHub answers it."""
    def check(name):
        return {"name": name, "status": "COMPLETED", "conclusion": "SUCCESS",
                "databaseId": 1,
                "checkSuite": {"workflowRun": {"workflow": {
                    "name": "CI", "resourcePath": ".github/workflows/main.yml"}}}}

    nodes = [{"number": number, "title": title, "headRefOid": "head",
              "isDraft": False,
              "mergeable": "CONFLICTING" if number in conflicts else "MERGEABLE",
              "commits": {"nodes": [{"commit": {
                  "oid": "head", "statusCheckRollup": {
                      "contexts": {"pageInfo": {"hasNextPage": False},
                                   "nodes": [check("lint")]}}}}]}}
             for number, title in prs]
    return {"data": {"viewer": {"login": "maintainer-1"}, "repository": {
        "defaultBranchRef": {"name": "main", "target": {
            "oid": "main-head", "statusCheckRollup": {
                "contexts": {"pageInfo": {"hasNextPage": False},
                             "nodes": [check("lint")]}}}},
        "pullRequests": {"pageInfo": {"hasNextPage": False}, "nodes": nodes},
        "recent": {"nodes": []},
        "refs": {"nodes": [{"name": tag} for tag in tags]}}}}


class Court:
    """A scratch checkout, stand-in commands, and a watcher to run in it."""

    def __init__(self, shards=None, config=None):
        self.base = os.path.realpath(tempfile.mkdtemp(prefix="court-watch-e2e-"))
        self.repo = os.path.join(self.base, "repo")
        self.bin = os.path.join(self.base, "bin")
        self.data = os.path.join(self.base, "data")
        for folder in (self.repo, self.bin, self.data,
                       os.path.join(self.repo, ".crystl", "scripts")):
            os.makedirs(folder, exist_ok=True)
        self.script = os.path.join(self.repo, ".crystl", "scripts",
                                   "court-watch.py")
        shutil.copy(SCRIPT, self.script)
        self.state = os.path.join(self.base, "state.json")
        self.lock = os.path.join(self.base, "lock")
        self.config = os.path.join(self.repo, ".crystl", "scripts",
                                   "court-watch.json")
        with open(self.config, "w", encoding="utf-8") as handle:
            json.dump(config or {"workflows": [], "ignoreChecks": []}, handle)
        self.write("bin/crystl", CRYSTL, executable=True)
        self.write("bin/gh", GH, executable=True)
        self.write("data/pids", "")
        self.write("data/gems.json", json.dumps(
            {"gems": [{"id": GEM, "name": "gem-1", "path": self.repo}]}))
        self.write("data/pending.json", '{"pending": []}')
        self.write("data/askuser.json", '{"askuser": []}')
        self.write("data/events.jsonl", "")
        self.write("data/github.json", json.dumps([page()]))
        self.shards(shards if shards is not None else [hand(), shard()])
        subprocess.run(["git", "init", "-q", self.repo], check=True)
        self.processes = []

    def write(self, name, text, executable=False):
        path = os.path.join(self.base, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        if executable:
            os.chmod(path, 0o755)
        return path

    def slow_gh(self):
        self.write("bin/gh", SLOW_GH, executable=True)

    def shards(self, rows):
        self.write("data/shards.json", json.dumps(rows))

    def env(self):
        return dict(os.environ, PATH=self.bin + os.pathsep + os.environ["PATH"],
                    COURT_TEST_DATA=self.data)

    def start(self, *extra, state=None, lock=None):
        return self.spawn("--state", state or self.state, "--lock", lock or self.lock,
                          *extra)

    def spawn(self, *extra):
        argv = [PYTHON, self.script] + list(extra)
        process = subprocess.Popen(argv, cwd=self.repo, env=self.env(),
                                   stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True)
        self.processes.append(process)
        return Watcher(process)

    def run_once(self, *extra):
        argv = [PYTHON, self.script, "--once"] + list(extra)
        return subprocess.run(argv, cwd=self.repo, env=self.env(),
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, timeout=60)

    def leftovers(self):
        """Stand-in processes this court started that are still running."""
        try:
            with open(os.path.join(self.data, "pids"), encoding="ascii") as handle:
                pids = {int(line) for line in handle.read().split() if line.strip()}
        except (OSError, ValueError):
            return set()
        alive = set()
        for pid in pids:
            try:
                os.kill(pid, 0)
                alive.add(pid)
            except OSError:
                pass
        return alive

    def clean(self):
        for process in self.processes:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=10)
            try:
                process.stdout.close()
            except (AttributeError, OSError):
                pass


class Watcher:
    """The child process, with its output collected on a thread.

    The thread reads the pipe with os.read, not through the buffered file, so
    closing that file in a test never has to wait for a lock this thread holds.
    """

    def __init__(self, process):
        self.process = process
        self.lines = []
        self.queue = queue.Queue()
        handle = process.stdout.fileno()
        self.reader = threading.Thread(target=self._read, args=(handle,), daemon=True)
        self.reader.start()

    def _read(self, handle):
        pending = b""
        try:
            while True:
                chunk = os.read(handle, 65536)
                if not chunk:
                    break
                pending += chunk
                while b"\n" in pending:
                    line, pending = pending.split(b"\n", 1)
                    self.queue.put(line.decode("utf-8", "replace"))
        except (OSError, ValueError):
            pass
        finally:
            self.queue.put(None)

    def until(self, needle, timeout=15.0):
        """The lines up to and including the first one holding needle."""
        deadline = time.time() + timeout
        while needle not in "\n".join(self.lines):
            left = deadline - time.time()
            if left <= 0:
                raise AssertionError("%r never printed; saw %r"
                                     % (needle, self.lines))
            try:
                line = self.queue.get(timeout=left)
            except queue.Empty:
                continue
            if line is None:
                raise AssertionError("%r never printed; saw %r"
                                     % (needle, self.lines))
            self.lines.append(line)
        return self.lines

    def settle(self, seconds=1.5):
        """Collect whatever is printed in the next few seconds."""
        deadline = time.time() + seconds
        while time.time() < deadline:
            try:
                line = self.queue.get(timeout=max(0.01, deadline - time.time()))
            except queue.Empty:
                break
            if line is None:
                break
            self.lines.append(line)
        return self.lines

    def stop(self, sig=signal.SIGTERM):
        if self.process.poll() is None:
            self.process.send_signal(sig)
        try:
            return self.process.wait(timeout=15)
        finally:
            try:
                self.process.stdout.close()
            except (AttributeError, OSError):
                pass


class CourtTest(unittest.TestCase):
    """A test with one scratch court, cleaned up afterwards."""

    court = None

    def court_at(self, *args, **kwargs):
        self.court = Court(*args, **kwargs)
        return self.court

    def tearDown(self):
        if self.court is None:
            return
        self.court.clean()
        deadline = time.time() + 5
        while self.court.leftovers() and time.time() < deadline:
            time.sleep(0.1)
        left = self.court.leftovers()
        shutil.rmtree(self.court.base, ignore_errors=True)
        self.assertEqual(left, set(), "stand-in processes were left running")
