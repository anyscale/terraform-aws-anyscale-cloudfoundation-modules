#!/usr/bin/env python3
"""Court watch: a read-only watch that prints what needs the maintainer, once.

    /usr/bin/python3 .crystl/scripts/court-watch.py           # watch; Ctrl-C stops it
    /usr/bin/python3 .crystl/scripts/court-watch.py --once    # everything open now
    .crystl/scripts/tests/run.sh                              # the tests

Every line wakes the crown, which relays it. A shard that is working or idle
prints nothing, and there is no heartbeat.

It reports, from Crystl, for every agent shard of this gem but the crown: an
unanswered question (lastTurnShape "asked" with no turn running, which is
workingDuration absent even when agentStatus says "working"), once, and one
line when it clears; the same question repeated at the end of a later turn
prints nothing; a failed turn ("errored"), once per turn and one
line when a turn runs again; waiting for input; blocked, with its class or
reason and detail; an agent process that has gone. This gem's approval and
question cards, once per id and once when settled, except a card an automatic
check settles within seconds. `crystl notify` reports of kind done and blocked
from the current hand's workers.

From GitHub:
- a pull request opened, merged, closed, marked ready or draft, or given new
  commits (not a draft's); its finished CI result with the failed checks named;
  its CI waiting for approval, as on a fork's; a merge conflict; each of the last
  two again when it ends
- new comments and reviews on an open pull request: its number, the author and
  the kind, never the text; a line per person and read, without bots and the
  account `gh` is signed in with
- CI on the default branch and each configured workflow, once per failed run and
  once when it works again; a run of such a workflow waiting for approval, and no
  longer; a configured workflow with no runs, once per setting
- each new release tag
And the notes section the settings name, with the lines added.

One thread owns the state, the output and every decision; reader threads only
fetch and hand back a snapshot or an error. A source that cannot be read, or
only partly, is not a change: the old value is kept, one WARN is printed once
the failure persists, and one line when it reads again. The state is written
atomically after printing, so a crash may repeat a line but never lose one. One
copy per checkout, held by a lock the system drops when the process dies. A
closed output, Ctrl-C, TERM and HUP stop it and its children; a fatal error
prints one line starting "STOPPED:" and exits non-zero.

`crystl events` does not replay what it missed, so worker reports sent while
the watch was off are not recovered: after every restart the crown reads
`crystl shards` and the hand's screen for anything sent meanwhile.

A workflow's runs are read back to the last one known; every tenth read, about
15 minutes apart, and the first go RUNS_BOUND runs back, for one that finished
late or was re-run, and look up by its ID each run read before it finished that
is older still. Not seen: a re-run of any other run that old, an attempt
replaced by the next between two reads, a run held by a deployment environment's
rules, and a comment on a pull request closed before the next read.

Settings are court-watch.json beside this file; a workflow file listed twice
prints a run that fits both entries twice. The state and lock files are in
the checkout's .crystl/. Python 3.9, standard library only.
"""
import argparse
import calendar
import fcntl
import itertools
import json
import os
import queue
import re
import signal
import subprocess
import sys
import threading
import time
import unicodedata

STATE_VERSION = 4         # 3 is upgraded; any other shape is rebuilt, not trusted
SHARD_POLL = 5.0          # seconds between reads of the shard list
CARD_POLL = 5.0           # seconds between reads of the card lists
GITHUB_POLL = 90.0        # seconds between reads of GitHub
NOTES_POLL = 90.0         # seconds between reads of the notes file
TICK = 1.0                # how often the main loop looks at output and readers
WARN_AFTER = 3            # failed reads in a row before a WARN, once it worked
QUIET_READS = 3           # reads with no question before an open one is cleared
CARD_GRACE = 3.0          # seconds an approval must hold before it is printed
RETRY = 5.0               # first wait after a failed read; it doubles to the interval
STREAM_RETRY = 1.0        # first wait before reconnecting the event stream
STREAM_GAP = 60.0         # the longest wait before reconnecting the event stream
STREAM_SETTLE = 30.0      # a stream up this long is reading again after a warning
COMMAND_TIMEOUT = 10      # seconds, for a crystl command
GH_TIMEOUT = 60           # seconds, for a gh command
TOUCH_EVERY = 30.0        # how often a quiet watch refreshes the state's mtime
STUCK_FACTOR = 6          # a source with no completed read for interval*this is stuck
SILENT_STREAM = 300.0     # an event stream this quiet, with changes, is restarted
SILENT_CHANGES = 3        # shard changes needed to call a silent stream stuck
RUNS_FIRST, RUNS_BOUND = 10, 100   # workflow runs read now, and at most
DEEP_EVERY = 10           # every so many reads, the first included, go that far back
SEEN_RUNS = 200           # run attempts remembered per workflow
LOOKUPS = 10              # runs looked up by ID, per workflow and deep read
TALK_OVERLAP = 300        # seconds of comments remembered, for one that shows late
TAG_RE = re.compile(r"^v\d+\.\d+\.\d+$")
FAILED_TURNS = ("errored", "failed", "error")
NAME_CAP, TITLE_CAP, QUESTION_CAP = 40, 80, 300
REASON_CAP, REPORT_CAP, CHECK_CAP = 120, 400, 200
WHAT_CAP, CARD_ID_CAP = 160, 60
NEW_ROW = {"question": "", "quiet": 0, "error": "", "blocked": "",
           "awaiting": False, "status": "", "gone": False}
NEED_KEYS = ("question", "error", "blocked", "awaiting", "status", "gone")
EVENT_TYPES = ("agent_status_changed,worker_notify,pending_changed,askuser_changed,"
               "shard_update")
NOTE_LINES, NOTE_CAP = 6, 120
WAITING = "waiting for approval"

STATE_NAME = "court-watch.state.json"
LOCK_NAME = "court-watch.lock"
CONFIG_NAME = "court-watch.json"


class Fatal(Exception):
    """Something this watch cannot go on without."""


class OutputClosed(Exception):
    """The reader of stdout has gone."""


# ---------------------------------------------------------------- text helpers

_INVISIBLE = {"Cc", "Cf", "Cs", "Co", "Zl", "Zp", "Cn"}


def clean(value, cap=0):
    """One line of printable text: control and invisible characters removed.

    Untrusted text (titles, names, questions, check names) goes through here
    before it is printed. A cap is a hard length; a cut is marked.
    """
    if value is None:
        return ""
    if not isinstance(value, str):
        value = str(value)
    text = re.sub(r"\s+", " ", "".join(
        " " if unicodedata.category(ch) in _INVISIBLE else ch
        for ch in value)).strip()
    if cap and len(text) > cap:
        return text[: cap - 1].rstrip() + "\u2026"
    return text


def dig(value, *keys):
    """value[key][key]..., or None as soon as a level is missing."""
    for key in keys:
        value = value.get(key) if isinstance(value, dict) else None
    return value


def jload(raw):
    try:
        return json.loads(raw) if raw else None
    except ValueError:
        return None


def fmt_span(seconds):
    return "%d minutes" % (seconds // 60)


# ---------------------------------------------------------------- configuration

DEFAULTS = {"workflows": [], "ignoreChecks": [], "notes": None}


def _check(condition, message):
    if not condition:
        raise Fatal("%s: %s" % (CONFIG_NAME, message))


def _strings(value, where, required, optional=()):
    """value must be an object of non-empty strings under known keys."""
    _check(isinstance(value, dict), "%s must be an object" % where)
    for key in value:
        _check(key in required + optional, '%s: unknown key "%s"' % (where, key))
    for key in set(required) | set(value):
        _check(isinstance(value.get(key), str) and value[key].strip(),
               "%s.%s must be a non-empty string" % (where, key))


def load_config(path):
    """The settings; an unknown key or bad value is fatal and names itself."""
    try:
        with open(path, encoding="utf-8") as handle:
            raw = json.load(handle)
    except FileNotFoundError:
        return dict(DEFAULTS)
    except (OSError, ValueError) as error:
        _check(False, "cannot be read: %s" % error)
    _check(isinstance(raw, dict), "must be a JSON object")
    for key in raw:
        _check(key in DEFAULTS, 'unknown key "%s"' % key)
    config = dict(DEFAULTS, **raw)
    for key in ("workflows", "ignoreChecks"):
        _check(isinstance(config[key], list), "%s must be a list" % key)
    for index, entry in enumerate(config["workflows"]):
        where = "workflows[%d]" % index
        _strings(entry, where, ("file",), ("branch", "event"))
        _check("/" not in entry["file"],
               "%s.file must be a workflow file name, such as example.yml" % where)
    config["workflows"] = [{"file": entry["file"], "branch": entry.get("branch"),
                            "event": entry.get("event")}
                           for entry in config["workflows"]]
    _check(all(isinstance(item, str) and item for item in config["ignoreChecks"]),
           "ignoreChecks must hold non-empty strings")
    if config["notes"] is not None:
        _strings(config["notes"], "notes", ("file", "start", "end"))
    return config


# ------------------------------------------------------------------- processes


class Runner:
    """The only way this watch talks to the world: no shell, every call timed.

    Every child is recorded while it lives, so a stop kills the ones in flight
    rather than waiting for them.
    """

    def __init__(self, root):
        self.root = root
        self.env = dict(os.environ, GH_PROMPT_DISABLED="1", GH_PAGER="cat",
                        PAGER="cat", NO_COLOR="1")
        self.lock = threading.Lock()
        self.live = set()
        self.stopping = False
        self.events = None

    def start(self, argv):
        """A child whose stdout is a pipe, or None if it could not start."""
        with self.lock:
            if self.stopping:
                return None
            try:
                proc = subprocess.Popen(argv, cwd=self.root, env=self.env,
                                        stdin=subprocess.DEVNULL,
                                        stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL)
            except OSError:
                return None
            self.live.add(proc)
            return proc

    def run(self, argv, timeout, failed=False):
        """The command's stdout, or None if it failed; `failed` wants it even then."""
        proc = self.start(argv)
        if proc is None:
            return None
        try:
            out, _ = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            return None
        finally:
            self.stop(proc)
        return out.decode("utf-8", "replace") if failed or proc.returncode == 0 else None

    def stop(self, proc):
        """Stop one child this runner started, and reap it."""
        if proc is None:
            return
        proc.kill()                            # does nothing to one already reaped
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
        try:
            if proc.stdout is not None:
                proc.stdout.close()
        except (OSError, ValueError):
            pass
        with self.lock:
            self.live.discard(proc)

    def stop_all(self):
        with self.lock:
            self.stopping = True
            procs = list(self.live)
        for proc in procs:
            self.stop(proc)


def find_checkout(start):
    """The main checkout, even when this runs from one of its worktrees."""
    common = Runner(start).run(["git", "rev-parse", "--path-format=absolute",
                                "--git-common-dir"], COMMAND_TIMEOUT)
    return os.path.dirname(common.strip() if common else os.path.dirname(start))


# ------------------------------------------------------------- Crystl snapshots


def blocked_text(blocked):
    """'reason: detail' for either spelling of a blocked object."""
    parts = (dig(blocked, "reason") or dig(blocked, "class"), dig(blocked, "detail"))
    return ": ".join(clean(part, REASON_CAP) for part in parts if part)


def is_crown(row):
    return bool(row.get("isCrown")) or dig(row, "hero", "role") == "Court Crown" \
        or dig(row, "hero", "avatarId") == "crown"


def find_hand(rows):
    """The hand: by its flag, then its hero's role, then the hero's id."""
    rows = [row for row in rows if isinstance(row, dict) and not row.get("isolated")]
    tests = (lambda row: row.get("isCourtHand"),
             lambda row: dig(row, "hero", "role") == "Court Hand",
             lambda row: dig(row, "hero", "avatarId") == "hand")
    return next((row for test in tests for row in rows if test(row)), None)


def shard_fact(row, is_hand):
    """What one shard row says, in the terms this watch reports."""
    status = clean(row.get("agentStatus"), NAME_CAP)
    shape = clean(row.get("lastTurnShape"), NAME_CAP).lower()
    blocked = blocked_text(row.get("blocked"))
    gone = bool(row.get("agentProcessGone"))
    running = row.get("workingDuration") is not None
    quiet_turn = gone or blocked or running
    turn = clean(row.get("lastTurnEndedAt"), 40) or "?"
    text = clean(row.get("lastTurnPreview"), QUESTION_CAP)
    return {"name": clean(row.get("name") or row.get("displayName"), NAME_CAP) or "?",
            "is_hand": is_hand, "awaiting": bool(row.get("awaitingInput")),
            "blocked": blocked, "running": running, "gone": gone, "turn": turn,
            "question": (turn, text) if shape == "asked" and not quiet_turn else None,
            "error": (turn, text) if shape in FAILED_TURNS and not quiet_turn else None,
            "status": "" if status in ("working", "idle") else status}


def shard_snapshot(rows):
    """(the hand, {shard id: fact}), or None if any row is only partly there."""
    if not isinstance(rows, list) or not all(dig(row, "id") for row in rows):
        return None
    hand, facts = find_hand(rows), {}
    for row in rows:
        if is_crown(row) or (row is not hand and row.get("bareShell")):
            continue
        if "awaitingInput" not in row or "agentProcessGone" not in row:
            return None
        facts[row["id"]] = shard_fact(row, row is hand)
    return hand, facts


def find_gem(runner, checkout):
    """The open Crystl gem at this checkout, or None."""
    doc = jload(runner.run(["crystl", "gems", "--json"], COMMAND_TIMEOUT))
    return next((gem for gem in dig(doc, "gems") or []
                 if dig(gem, "path") == checkout and gem.get("id")), None)


class Gem:
    """The open gem at this checkout: found once, and found again after a miss.

    `changed` says the gem was found again under another id, so a stream bound
    to the old one has to reconnect.
    """

    def __init__(self, runner, checkout):
        self.runner, self.checkout, self.row = runner, checkout, None
        self.was, self.changed = None, False

    def get(self):
        if self.row is None:
            found = find_gem(self.runner, self.checkout)
            if found and self.was and found["id"] != self.was:
                self.changed = True
            self.row = found
        return self.row

    def forget(self):
        self.was, self.row = dig(self.row, "id") or self.was, None


def fetch_shards(runner, gem):
    """((the hand, facts), error): the gem's shard list."""
    row = gem.get()
    if row is None:
        return None, "no open Crystl gem for %s; open it in Crystl first" % gem.checkout
    snapshot = shard_snapshot(jload(runner.run(
        ["crystl", "shards", "--gem", row["id"], "--json"], COMMAND_TIMEOUT)))
    if snapshot is None:
        gem.forget()               # it may have been reopened: look it up again
        return None, "can't read the shard list from Crystl"
    return snapshot, None


# ------------------------------------------------------------------- the cards


def card_of(row):
    """One card: its label, whether it is a question, and what it asks."""
    given = row.get("tool_input") or {}
    asked = row.get("questions") or dig(given, "questions")
    tool = clean(row.get("tool_name"), NAME_CAP)
    question = bool(asked) or tool == "AskUserQuestion"
    if question:
        what = asked[0].get("question") or asked[0].get("header") if asked else ""
        if asked and len(asked) > 1:
            more = " (+%d more)" % (len(asked) - 1)
            what = clean(what, WHAT_CAP - len(more)) + more
    else:
        what = "%s: %s" % (tool, dig(given, "command") or dig(given, "file_path")
                           or json.dumps(given, sort_keys=True))
    who = clean(row.get("shard"), NAME_CAP)
    return {"question": question, "what": clean(what, WHAT_CAP),
            "label": "%s %s%s" % ("question" if question else "approval",
                                  clean(row["id"], CARD_ID_CAP),
                                  " (%s)" % who if who else "")}


def fetch_cards(runner, gem):
    """({id: card}, error): this gem's approval and question cards.

    A question is in both lists with one id; `askuser`, read last, wins. A card
    that doesn't say whose it is is shown.
    """
    gem = gem.get()
    if gem is None:
        return None, "no open Crystl gem to read cards for"
    cards = {}
    for source in ("pending", "askuser"):
        rows = dig(jload(runner.run(["crystl", source, "--json"], COMMAND_TIMEOUT)),
                   source)
        if not isinstance(rows, list) or not all(dig(row, "id") for row in rows):
            return None, "can't read the approval and question cards from Crystl"
        for row in rows:
            if (row.get("gem_id") or row.get("gem") or gem["id"]) \
                    in (gem["id"], gem.get("path"), gem.get("name")):
                cards[str(row["id"])] = card_of(row)
    return cards, None


# ------------------------------------------------------------ GitHub snapshots

GH_QUERY = """
query($owner: String!, $repo: String!, $endCursor: String) {
  viewer { login }
  repository(owner: $owner, name: $repo) {
    defaultBranchRef { name target { ... on Commit { oid ...checks } } }
    pullRequests(states: OPEN, first: 100, after: $endCursor) {
      pageInfo { hasNextPage endCursor }
      nodes { number title headRefOid isDraft mergeable
              comments(last: 50) { nodes { id createdAt author { __typename login } } }
              reviews(last: 50) { nodes { id submittedAt state
                                          author { __typename login } } }
              commits(last: 1) { nodes { commit { ...checks
                checkSuites(first: 100) { pageInfo { hasNextPage } nodes {
                  conclusion workflowRun { databaseId } } } } } } }
    }
    refs(refPrefix: "refs/tags/", first: 100,
         orderBy: {field: TAG_COMMIT_DATE, direction: DESC}) {
      nodes { name }
    }
  }
}
fragment checks on Commit {
  statusCheckRollup { contexts(first: 100) { pageInfo { hasNextPage } nodes {
    ... on CheckRun { name status conclusion databaseId
                      checkSuite { workflowRun { workflow { name resourcePath } } } }
    ... on StatusContext { context state }
  } } }
}
"""


def check_result(check):
    """pass, fail, or None for a check that has not finished."""
    if check.get("status", "COMPLETED").upper() != "COMPLETED":
        return None
    value = (check.get("conclusion") or check.get("state") or "").lower()
    if value in ("success", "neutral", "skipped"):
        return "pass"
    return None if value in ("cancelled", "stale", "pending", "expected", "") else "fail"


def rollup(commit, ignore, watched=()):
    """{ci, failed}: what the checks of one commit finished with, or unknown.

    A check run by a watched workflow is left out where that workflow reports
    its own runs. More than 100 checks makes this commit unknown.
    """
    contexts = dig(commit, "statusCheckRollup", "contexts")
    if dig(contexts, "nodes") is None or dig(contexts, "pageInfo", "hasNextPage"):
        return {"ci": None, "failed": []}
    best = {}
    for check in contexts["nodes"]:
        name = clean(check.get("name") or check.get("context"), CHECK_CAP)
        path = dig(check, "checkSuite", "workflowRun", "workflow", "resourcePath") or ""
        if os.path.basename(path) in watched \
                or any(name.startswith(prefix) for prefix in ignore):
            continue
        key = (path, name)
        serial = check.get("databaseId") or 0
        if key not in best or best[key][0] <= serial:   # a re-run replaces it
            best[key] = (serial, name, check_result(check))
    failed = sorted({name for _, name, result in best.values() if result == "fail"})
    if failed:
        return {"ci": "fail", "failed": failed}
    if not best or any(result is None for _, _, result in best.values()):
        return {"ci": None, "failed": []}
    return {"ci": "pass", "failed": []}


def waits_for_approval(commit, was, head):
    """Whether a workflow run of this commit is held until someone approves it.

    A held run is a check suite with no checks, so the roll-up doesn't show it.
    A commit whose runs aren't there yet, or not all read, keeps the old answer.
    """
    suites = dig(commit, "checkSuites")
    runs = [suite for suite in dig(suites, "nodes") or () if dig(suite, "workflowRun")]
    if any(suite.get("conclusion") == "ACTION_REQUIRED" for suite in runs):
        return True
    unknown = dig(suites, "nodes") is None or dig(suites, "pageInfo", "hasNextPage") \
        or (not runs and head != was.get("head"))
    return bool(unknown and was.get("held"))


REVIEW_KINDS = {"APPROVED": "approved", "CHANGES_REQUESTED": "changes requested"}


def read_talk(node, viewer):
    """[(key, author, kind)]: a pull request's comments and reviews, oldest first.

    An inline comment always belongs to a review, a reply to one of its own, so
    reviews cover them. The key sorts by time. The author is None for a bot and
    for the account `gh` is signed in with: remembered, never printed.
    """
    found = []
    for field, when in (("comments", "createdAt"), ("reviews", "submittedAt")):
        for item in dig(node, field, "nodes") or ():
            if not dig(item, when):
                continue                         # a review not submitted yet
            login = dig(item, "author", "login") or "ghost"      # a deleted account
            silent = login == viewer or dig(item, "author", "__typename") == "Bot"
            kind = "comment" if field == "comments" else \
                REVIEW_KINDS.get(item.get("state"), "reviewed")
            found.append(("%s %s" % (item[when], item.get("id")),
                          None if silent else clean(login, NAME_CAP) or "?", kind))
    return sorted(found, key=lambda item: item[0])


def talk_start(keys):
    """The key TALK_OVERLAP before the newest one, or '' without any."""
    if not keys:
        return ""
    form = "%Y-%m-%dT%H:%M:%SZ"
    newest = calendar.timegm(time.strptime(max(keys).split(" ")[0], form))
    return time.strftime(form, time.gmtime(newest - TALK_OVERLAP))


def keep_finished(old, new, head):
    """A run in progress never replaces the last finished result of the same commit."""
    if new.get("ci") is None and old.get("ci") and old.get("head") == head:
        return {"ci": old["ci"], "failed": old.get("failed") or [], "head": head}
    return dict(new, head=head)


def read_github(runner):
    """(the repository, its open pull requests, the account), or None if not all read.

    `gh` follows the cursor itself and, with --slurp, returns every page as one
    JSON array, so one call reads the lot. If it fails, nothing in it is known.
    """
    argv = ["gh", "api", "graphql", "--paginate", "--slurp",
            "-F", "owner={owner}", "-F", "repo={repo}", "-f", "query=" + GH_QUERY]
    pages = jload(runner.run(argv, GH_TIMEOUT))
    if not isinstance(pages, list) or not pages:
        return None
    pulls = []
    for page in pages:
        if not isinstance(page, dict) or page.get("errors"):
            return None
        repo, viewer = dig(page, "data", "repository"), dig(page, "data", "viewer", "login")
        if not viewer or not isinstance(repo, dict) \
                or not isinstance(repo.get("defaultBranchRef"), dict):
            return None
        found = dig(repo, "pullRequests")
        if not isinstance(found, dict) or not isinstance(found.get("nodes"), list):
            return None
        pulls += found["nodes"]
    if dig(pages[-1], "data", "repository", "pullRequests", "pageInfo", "hasNextPage"):
        return None                 # the cursor never finished
    for node in pulls:
        if not isinstance(node, dict) or node.get("number") is None \
                or not isinstance(node.get("headRefOid"), str) \
                or not isinstance(node.get("isDraft"), bool) \
                or not isinstance(node.get("title"), str):
            return None             # a pull request row we cannot trust
    return dig(pages[0], "data", "repository"), pulls, viewer


def pull_request(node, was, ignore):
    """One open pull request, in the terms this watch reports."""
    commits, head = dig(node, "commits", "nodes") or [{}], node.get("headRefOid") or ""
    mergeable = node.get("mergeable")
    if mergeable not in ("MERGEABLE", "CONFLICTING"):
        mergeable = was.get("mergeable") or ""       # UNKNOWN is not a change
    commit = commits[0].get("commit")
    check, held = rollup(commit, ignore), waits_for_approval(commit, was, head)
    if held and check["ci"] == "pass":
        check = {"ci": None, "failed": []}           # the held runs are still to come
    return dict(keep_finished(was, check, head), mergeable=mergeable, held=held,
                title=clean(node.get("title"), TITLE_CAP),
                draft=bool(node.get("isDraft")))


def github_snapshot(repo, pulls, old, ignore, watched=()):
    """GitHub as it is now; a part that could not be read keeps its old value.

    `watched` is the workflow files reported on their own lines: their checks
    are left out of the default branch's roll-up, and never out of a pull
    request's.
    """
    new = dict({"branch": "main", "main": {}, "prs": {}, "tags": []}, **old)
    target = dig(repo, "defaultBranchRef", "target")
    if target is not None:
        new["branch"] = clean(repo["defaultBranchRef"]["name"], NAME_CAP)
        new["main"] = keep_finished(new["main"], rollup(target, ignore, watched),
                                    target.get("oid") or "")
    if pulls is not None:
        new["prs"] = {str(node["number"]): pull_request(
            node, new["prs"].get(str(node["number"])) or {}, ignore)
            for node in pulls}
    tags = dig(repo, "refs", "nodes")
    if tags is not None:
        new["tags"] = [node["name"] for node in tags if TAG_RE.match(node["name"])]
    return new


def run_order(item):
    """(serial, attempt) from a run's 'serial.attempt'."""
    serial, _, attempt = str(item).partition(".")
    return (int(serial) if serial.isdigit() else 0,
            int(attempt) if attempt.isdigit() else 0)


def setting(entry):
    """What one configured workflow asks for: its key in the state."""
    return entry["file"] + (" on " + entry["branch"] if entry.get("branch") else "") \
        + (" for " + entry["event"] if entry.get("event") else "")


def run_of(serial, attempt, conclusion, branch):
    """One run. Only a finished one is `known`.

    A run held for approval counts as completed on GitHub, but not here.
    """
    return {"id": "%s.%s" % (serial, attempt or 1), "serial": int(serial),
            "attempt": int(attempt or 1), "branch": clean(branch, NAME_CAP) or "?",
            "known": conclusion not in (None, "", "action_required"),
            "result": check_result({"conclusion": conclusion})}


def fetch_runs(runner, entry, limit):
    """The newest runs, oldest first, or None."""
    argv = ["gh", "run", "list", "--workflow", entry["file"], "--limit", str(limit),
            "--json", "databaseId,attempt,conclusion,headBranch,workflowName"]
    for key in ("branch", "event"):
        if entry.get(key):
            argv += ["--" + key, entry[key]]
    doc = jload(runner.run(argv, GH_TIMEOUT))
    if not isinstance(doc, list):
        return None
    runs = [run_of(run["databaseId"], run.get("attempt"), run.get("conclusion"),
                   run.get("headBranch")) for run in doc if isinstance(run, dict)]
    return sorted(runs, key=lambda run: (run["serial"], run["attempt"]))


def look_up(runner, serials):
    """(the runs with these IDs, the IDs GitHub no longer has).

    One that can't be read is in neither, so it is looked up again.
    """
    runs, gone = [], []
    for serial in serials:
        doc = jload(runner.run(["gh", "api", "repos/{owner}/{repo}/actions/runs/" + serial],
                               GH_TIMEOUT, failed=True))
        if str(dig(doc, "id")) == serial:
            runs.append(run_of(serial, doc.get("run_attempt"), doc.get("conclusion"),
                               doc.get("head_branch")))
        elif dig(doc, "status") == "404":
            gone.append(serial)
    return runs, gone


def fetch_held(runner):
    """Every run held for approval, however old, or None."""
    pages = jload(runner.run(
        ["gh", "api", "repos/{owner}/{repo}/actions/runs?status=action_required"
         "&per_page=100", "--paginate", "--slurp"], GH_TIMEOUT))
    if not isinstance(pages, list) or not pages or not all(
            isinstance(dig(page, "workflow_runs"), list) for page in pages):
        return None
    return [run for page in pages for run in page["workflow_runs"]]


def held_for(entry, runs):
    """{run id: branch}: the held runs one configured workflow asks for."""
    return {str(run["id"]): clean(run.get("head_branch"), NAME_CAP) or "?"
            for run in runs
            if os.path.basename((run.get("path") or "").partition("@")[0]) == entry["file"]
            and entry.get("branch") in (None, run.get("head_branch"))
            and entry.get("event") in (None, run.get("event"))}


def no_such_workflow(runner, file):
    """Whether GitHub answers, and lists no workflow with this file name."""
    listed = jload(runner.run(["gh", "workflow", "list", "--all", "--limit", "1000",
                               "--json", "path"], GH_TIMEOUT))
    return isinstance(listed, list) and file not in [
        os.path.basename(dig(item, "path") or "") for item in listed]


def workflow_snapshot(runner, config, old, deep=False):
    """({setting: entry}, files unread); an unread file keeps its old entry.

    A run's identity includes its attempt, so a failure that passes on a re-run
    clears. A workflow's first read and a deep one take RUNS_BOUND runs; the
    others read back until a run already remembered is reached. A deep one also
    looks up the awaited runs that are neither held nor among those.
    """
    out, bad = {}, []
    held = fetch_held(runner) if config["workflows"] else []
    for entry in config["workflows"]:
        key = setting(entry)
        was = old.get(key) or {}
        seen = set(was.get("seen") or ())
        limits = (RUNS_BOUND,) if deep or not seen else (RUNS_FIRST, RUNS_BOUND)
        for limit in limits:
            runs = fetch_runs(runner, entry, limit)
            if runs is None or not seen or len(runs) < limit \
                    or any(run["id"] in seen for run in runs):
                bounded = False
                break
        else:
            bounded = True
        if runs is None and not seen and no_such_workflow(runner, entry["file"]):
            runs = []
        if runs is None:
            bad.append(entry["file"])
            if key in old:
                out[key] = dict(was)
            continue
        waiting = None if held is None else held_for(entry, held)
        read = {str(run["serial"]) for run in runs} | set(waiting or ())
        older, gone = look_up(runner, [
            serial for serial in was.get("awaited") or () if deep and serial not in read
        ][:LOOKUPS])
        out[key] = {"runs": older + runs, "bounded": bounded, "held": waiting, "gone": gone}
    return out, bad + (["workflows waiting for approval"] if held is None else [])


def pr_state(runner, number):
    """The state GitHub gives one pull request now, or None if that is unknown."""
    return dig(jload(runner.run(["gh", "pr", "view", str(number), "--json", "state"],
                                GH_TIMEOUT)), "state")


def fetch_github(runner, config, old):
    """(snapshot, error): the GraphQL picture, read all at once or not at all."""
    read = read_github(runner)
    if read is None:
        return None, "can't read GitHub (check that gh is logged in and online)"
    repo, pulls, viewer = read
    old = old or {}
    watched = {entry["file"] for entry in config["workflows"]}
    snapshot = github_snapshot(repo, pulls, old, config["ignoreChecks"], watched)
    closed = {}
    for number in set(old.get("prs") or ()) - set(snapshot["prs"]):
        state = pr_state(runner, number)
        if state in ("MERGED", "CLOSED"):
            closed[number] = state            # otherwise keep it and look again
    snapshot["closed"] = closed
    snapshot["said"] = {str(node["number"]): read_talk(node, viewer) for node in pulls}
    return snapshot, None


def fetch_workflows(runner, config, old, deep=False):
    """(workflows, error): each configured workflow's runs, and what was unread."""
    workflows, bad = workflow_snapshot(runner, config, old or {}, deep)
    return workflows, "can't read the runs of %s" % ", ".join(bad) if bad else None


def fetch_notes(spec, checkout):
    """(the section's text, error); without both its markers it can't be read."""
    try:
        with open(os.path.join(checkout, spec["file"]), encoding="utf-8",
                  errors="replace") as handle:
            text = handle.read()
    except OSError:
        return None, "can't read %s" % clean(spec["file"], 80)
    for which in ("start", "end"):
        section, found, text = text.partition(spec[which])
        if not found:
            return None, 'can\'t find the %s marker "%s" in %s' % (
                which, clean(spec[which], 80), clean(spec["file"], 80))
    return section, None


# ------------------------------------------------------------------- the watch


def _needs_person(row):
    """Whether a shard row as remembered is something a person must answer."""
    return any(row.get(key) for key in NEED_KEYS)


def newest_seen(seen, runs):
    """The remembered run attempts, the page's added, keeping the newest."""
    return sorted(seen | {run["id"] for run in runs}, key=run_order)[-SEEN_RUNS:]


class Watch:
    """Turns snapshots into the lines to print, remembering what was printed.

    Only the main loop calls in here, so the state and the output need no lock.
    A plan returns a new value and never edits the old one, so a reader may hold
    a reference to the value it was last given.
    """

    def __init__(self, config, state, emit, save, clock=time.monotonic):
        self.config, self.sources = config, state["sources"]
        self.emit, self.save, self.clock = emit, save, clock
        self.held = {}                # card id -> when it was first seen
        self.waiting = []             # reports for a hand not known yet

    def apply(self, name, payload):
        """Print what one source's snapshot changes, then save what was reported."""
        value, lines = getattr(self, "plan_" + name)(payload)
        for line in lines:
            self.emit(line)
        if value != self.sources.get(name):
            self.sources[name] = value
            self.save()
        return lines

    # -- Crystl shards

    def plan_shards(self, payload):
        hand, facts = payload
        old = self.sources.get("shards") or {"rows": {}}
        was, lines = old["rows"], []
        lost = "hand" in old and old["hand"] is None
        if hand is None:
            return {"hand": None, "rows": was}, [] if lost else ["no hand found"]
        hand_name = clean(hand.get("name") or hand.get("displayName"), NAME_CAP) or "?"
        if old.get("hand", hand["id"]) != hand["id"]:
            lines.append("the hand is %s%s" % ("" if lost else "now ", hand_name))
        waiting, self.waiting = self.waiting, []
        lines += [line for lead, line in waiting if lead == hand["id"]]
        rows = {}
        for shard_id, fact in facts.items():
            rows[shard_id], row_lines = self._row_lines(was.get(shard_id) or {}, fact)
            lines += row_lines
        for shard_id, before in was.items():
            if shard_id not in facts and _needs_person(before):
                lines.append("%s: closed" % before["name"])
        return {"hand": hand["id"], "rows": rows}, lines

    @staticmethod
    def _row_lines(was, fact):
        lead = "waiting for the maintainer" if fact["is_hand"] else "waiting for an answer"
        row = dict(NEW_ROW, **was)
        row["name"] = fact["name"]
        said = []
        if fact["question"]:
            text = fact["question"][1] or row["question"] or "no text"
            if not was.get("question") or text != (was.get("question") or ""):
                said.append("%s (%s)" % (lead, text))
            row.update(question=text, quiet=0)
        elif fact["running"]:
            row["quiet"] = 0              # a new turn is under way: the mark is stale
        elif row["question"]:
            row["quiet"] += 1
            if row["quiet"] >= QUIET_READS:
                said.append("no longer " + lead)
                row["question"] = ""
        if fact["error"]:
            turn, text = fact["error"]
            if turn != row["error"]:
                said.append("turn failed (%s)" % (text or "no text"))
            row["error"] = turn
        elif fact["running"] and row["error"]:
            said.append("working again")
            row["error"] = ""
        elif row["error"] and not fact["running"] and not fact["blocked"] \
                and not fact["gone"] and fact["turn"] not in ("?", row["error"]) \
                and fact["turn"] > row["error"]:
            said.append("working again")  # a later turn ended without failing
            row["error"] = ""
        for key, now, cleared in (
                ("blocked", "blocked (%s)" % fact["blocked"], "no longer blocked"),
                ("awaiting", "waiting for input", "no longer waiting for input"),
                ("status", fact["status"], "no longer %s" % row["status"]),
                ("gone", "no agent process", "agent process back")):
            if fact[key] != row[key]:
                said.append(now if fact[key] else cleared)
                row[key] = fact[key]
        return row, ["%s: %s" % (row["name"], text) for text in said]

    def needs_person(self, cards=True):
        """How many things are waiting on a person, from what is known now."""
        rows = (dig(self.sources, "shards", "rows") or {}).values()
        count = sum(map(_needs_person, rows))
        return count + len(self.sources.get("cards") or ()) if cards else count

    # -- Crystl cards

    def plan_cards(self, cards, grace=CARD_GRACE):
        """An approval waits out `grace`: an automatic check may settle it."""
        now, lines = self.clock(), []
        printed = dict(self.sources.get("cards") or {})       # id -> label
        self.held = {key: self.held.get(key, now) for key in cards}
        for key, card in cards.items():
            if key not in printed and ((card["question"] and card["what"])
                                       or now - self.held[key] >= grace):
                lines.append(card["label"] + (": " + card["what"] if card["what"] else ""))
                printed[key] = card["label"]
        for key in set(printed) - set(cards):
            lines.append("%s: settled" % printed.pop(key))
        return printed, lines

    # -- GitHub

    def plan_github(self, snapshot):
        old = self.sources.get("github")
        snapshot["talk"], talk = self._talk_lines(
            snapshot.pop("said"), dig(old, "talk"))
        if old is None:
            return snapshot, self.picture(snapshot) + self.attention(snapshot)
        lines = []
        main, old_prs, prs = snapshot["main"], old["prs"], snapshot["prs"]
        if main["ci"] and main["ci"] != old["main"].get("ci"):
            lines.append("%s CI: %s" % (snapshot["branch"], self._outcome(main)))
        for number in sorted(prs, key=int):
            pr = prs[number]
            was = old_prs.get(number)
            said = []
            if was is None:
                said.append("opened")
                was = dict(pr, mergeable="", ci=None, held=False)   # still news
            if pr["draft"] != was["draft"]:
                said.append("marked draft" if pr["draft"] else "ready for review")
            if pr["head"] != was["head"] and not pr["draft"]:
                said.append("new commits %s" % pr["head"][:7])
            if pr["mergeable"] != was["mergeable"]:
                if pr["mergeable"] == "CONFLICTING":
                    said.append("merge conflict")
                elif was["mergeable"] == "CONFLICTING":
                    said.append("no merge conflict")
            lines += ["PR #%s: %s (%s)" % (number, text, pr["title"]) for text in said]
            if pr["held"] != was.get("held", False):
                lines.append("PR #%s CI: %s" % (number, WAITING if pr["held"]
                                                else "no longer " + WAITING))
            if pr["ci"] and any(pr[key] != was[key] for key in ("ci", "failed", "head")):
                lines.append("PR #%s CI: %s" % (number, self._outcome(pr)))
        lines += talk
        for number in sorted(set(old_prs) - set(prs), key=int):
            gone = snapshot["closed"].get(number)
            if gone:
                lines.append("PR #%s: %s (%s)" % (number, gone.lower(),
                                                  old_prs[number]["title"]))
            else:
                prs[number] = old_prs[number]     # not in the page: read it again
        page = snapshot["tags"]               # newest first, by commit date
        known = set(old["tags"])
        remembered = [index for index, tag in enumerate(page) if tag in known]
        cut = remembered[-1] + 1 if remembered else len(page)
        lines += ["release tag: %s" % tag
                  for tag in reversed(page[:cut]) if tag not in known]
        snapshot["tags"] = list(dict.fromkeys(page + list(old["tags"])))[:1000]
        return snapshot, lines

    @staticmethod
    def _talk_lines(said, talk):
        """(what is remembered, lines): who commented or reviewed since the last read.

        `talk` is the newest keys read, or None before the first read. Anything
        older than those is not news: a deleted comment lets an older one onto the
        page, and a reopened pull request brings all of its own.
        """
        keys = {key for items in said.values() for key, _, _ in items}
        lines, start = [], talk_start(talk)
        for number in sorted(said if talk is not None else (), key=int):
            people = {}
            for key, who, kind in said[number]:
                if who and key >= start and key not in talk:
                    people.setdefault(who, {})[kind] = True
            lines += ["PR #%s: %s by %s" % (number, ", ".join(kinds), who)
                      for who, kinds in people.items()]
        keys.update(talk or ())
        start = talk_start(keys)
        return sorted(key for key in keys if key >= start), lines

    def plan_workflows(self, now):
        """One line per new failed run, and one when the workflow works again.

        Every 'id.attempt' read so far is remembered, and the lowest id among
        them is the floor. A run is new when its id is not remembered and is
        above the floor, or is a remembered id at a higher attempt. Older
        history is below the floor and says nothing, whichever page GitHub
        returns. Whether the workflow is failing follows its newest run that
        passed or failed, and only that run can say it is passing again.

        A run read before it finished, or held for approval, is awaited: its
        first result is news whatever its age.
        """
        was, lines = self.sources.get("workflows") or {}, []
        for entry in sorted(self.config["workflows"], key=setting):
            name, key = entry["file"], setting(entry)
            payload, before = now.get(key) or {}, was.get(key) or {}
            page = payload.get("runs")
            if page is None:                  # unread: what was known stays
                continue
            seen = set(before.get("seen") or ())
            mark, failing = before.get("mark") or "", bool(before.get("failing"))
            held_was = before.get("held") or {}
            held = held_was if payload.get("held") is None else payload["held"]
            lines += ["%s: no longer %s (%s)" % (name, WAITING, held_was[run])
                      for run in sorted(set(held_was) - set(held), key=int)]
            lines += ["%s: %s (%s)" % (name, WAITING, held[run])
                      for run in sorted(set(held) - set(held_was), key=int)]
            runs = sorted({run["id"]: run for run in page if run["known"]}.values(),
                          key=lambda run: (run["serial"], run["attempt"]))
            awaited = set(before.get("awaited") or ()) | (set(held) - set(held_was)) \
                | {str(run["serial"]) for run in page if not run["known"]}
            if not (before or page or held):
                lines.append("%s: no runs found" % clean(key, CHECK_CAP))
            if payload.get("bounded"):
                lines.append("%s: more than %d runs; the older ones were not read"
                             % (name, RUNS_BOUND))
            attempts = {}
            for item in seen:
                serial, attempt = run_order(item)
                attempts[serial] = max(attempts.get(serial, 0), attempt)
            floor = min(attempts, default=0)
            newest = next((run for run in reversed(runs) if run["result"]), None)
            if not before and newest:         # nothing known: seed and say what fails
                mark, failing = newest["id"], newest["result"] == "fail"
                if failing:
                    lines.append("%s: failing (%s)" % (name, newest["branch"]))
            elif before:
                failed = failing              # or a failure this read shows
                for run in runs:
                    known = attempts.get(run["serial"])
                    if run["result"] == "fail" and (
                            run["attempt"] > known if known is not None else
                            run["serial"] > floor or str(run["serial"]) in awaited):
                        lines.append("%s: failed (%s)" % (name, run["branch"]))
                        failed = True
                if newest and run_order(newest["id"]) > run_order(mark):
                    if failed and newest["result"] == "pass":
                        lines.append("%s: passing again" % name)
                    mark, failing = newest["id"], newest["result"] == "fail"
            kept = [run for run in runs if run["serial"] >= floor]
            awaited -= {str(run["serial"]) for run in runs} | set(payload.get("gone") or ())
            now[key] = {"seen": newest_seen(seen, kept), "failing": failing,
                        "mark": mark, "held": held,
                        "awaited": sorted(awaited, key=int)[-SEEN_RUNS:]}
        return now, lines

    @staticmethod
    def _outcome(check):
        if check["ci"] == "fail":
            return "fail (%s)" % clean(", ".join(check["failed"]), CHECK_CAP)
        return check["ci"] or "pending"

    def attention(self, snapshot):
        """What a first start shows of pull requests and the default branch."""
        lines = []
        for number in sorted(snapshot["prs"], key=int):
            pr = snapshot["prs"][number]
            if pr["mergeable"] == "CONFLICTING":
                lines.append("PR #%s: merge conflict (%s)" % (number, pr["title"]))
            if pr["held"]:
                lines.append("PR #%s CI: %s" % (number, WAITING))
            if pr["ci"] == "fail":
                lines.append("PR #%s CI: %s" % (number, self._outcome(pr)))
        if snapshot["main"]["ci"] == "fail":
            lines.append("%s CI: %s" % (snapshot["branch"],
                                        self._outcome(snapshot["main"])))
        return lines

    def picture(self, snapshot):
        """The one GitHub line a first start prints."""
        count, tags = len(snapshot["prs"]), snapshot["tags"]
        return ["GitHub: %d open PR%s, latest tag %s" % (
            count, "" if count == 1 else "s", tags[0] if tags else "none")]

    # -- notes

    def plan_notes(self, section):
        spec = self.config["notes"]
        old = self.sources.get("notes")
        if old is None or section == old:
            return section, []
        before = old.splitlines()
        added = [clean(line, NOTE_CAP) for line in section.splitlines()
                 if line.strip() and line not in before]
        where = clean(spec["start"], 40)
        if not added:
            return section, ['%s: the lines under "%s" changed' % (spec["file"], where)]
        more = len(added) - NOTE_LINES
        return section, ['%s: %d line%s added under "%s": %s%s' % (
            spec["file"], len(added), "" if len(added) == 1 else "s", where,
            "; ".join('"%s"' % line for line in added[:NOTE_LINES]),
            "; and %d more" % more if more > 0 else "")]

    # -- worker reports

    def plan_events(self, frame):
        """A done or blocked report from one of the current hand's workers.

        A report addressed to a hand the watch does not know yet waits for the
        next good shard read, and is dropped then if that hand is not the hand.
        """
        data = frame.get("data") or {}
        if frame.get("type") != "worker_notify" \
                or data.get("kind") not in ("done", "blocked"):
            return None, []
        text = clean(data.get("text"), REPORT_CAP)
        line = "%s notify %s%s" % (clean(data.get("shard"), NAME_CAP) or "?",
                                   data["kind"], ": " + text if text else "")
        lead = data.get("lead_shard_id")
        if lead == dig(self.sources, "shards", "hand"):
            return None, [line]
        self.waiting = (self.waiting + [(lead, line)])[-20:]
        return None, []


# ------------------------------------------------------------ output and state


def emit_line(text):
    """Write one line now; the reader is gone if this raises OutputClosed."""
    try:
        os.write(1, (text + "\n").encode("utf-8", "replace"))
    except OSError as error:
        raise OutputClosed(str(error))


def output_open():
    """Whether anything is still reading stdout.

    A zero-byte write is what tells on macOS: it fails with EPIPE once the
    reader has gone, while a poll of the write end does not report it.
    """
    try:
        os.write(1, b"")
        return True
    except OSError:
        return False


def fresh_state():
    return {"version": STATE_VERSION, "sources": {}}


def upgrade(state, config):
    """Give a version 3 state today's shape. What it lacks is not known yet.

    Its workflows were kept by file, one without runs too. An empty notes section
    meant that the start marker was missing.
    """
    sources = state["sources"]
    if sources.get("workflows"):
        sources["workflows"] = {
            setting(entry): sources["workflows"][entry["file"]]
            for entry in config["workflows"]
            if dig(sources["workflows"], entry["file"], "seen")}
    if sources.get("notes") == "":
        del sources["notes"]
    state["version"] = STATE_VERSION


def load_state(path, config=DEFAULTS):
    """(state, problem): what was saved, and one line about anything wrong."""
    try:
        with open(path, encoding="utf-8") as handle:
            doc = json.load(handle)
    except FileNotFoundError:
        return fresh_state(), None
    except (OSError, ValueError) as error:
        return fresh_state(), "could not be read (%s)" % clean(error, 120)
    if dig(doc, "version") not in (3, STATE_VERSION) \
            or not isinstance(dig(doc, "sources"), dict):
        return fresh_state(), "is from an older version"
    if doc["version"] == 3:
        upgrade(doc, config)
    return doc, None


def save_state(path, state):
    """Write the state atomically: a reader sees the old file or the new one."""
    try:
        with open(path + ".new", "w", encoding="utf-8") as handle:
            json.dump(state, handle, sort_keys=True)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(path + ".new", path)
    except OSError as error:
        raise Fatal("cannot write the state file: %s" % error)


def take_lock(path):
    """(file, ''): the open file holds the lock; or (None, the process that does)."""
    handle = open(path, "a+", encoding="ascii")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.seek(0)
        owner = handle.read(20)
        handle.close()
        return None, owner
    handle.truncate(0)
    handle.write(str(os.getpid()))
    handle.flush()
    return handle, ""


# --------------------------------------------------------------------- readers


class Reader(threading.Thread):
    """Fetches one source, and puts (name, payload, error) on the queue.

    It never prints, saves or writes the state: the main loop decides, and only
    the main loop calls failed and worked. A failed read waits again at twice
    the last wait, up to the interval; a partly read one waits the interval. The
    event stream, whose read never returns while it is up, says it is back only
    once it has stayed up for `settle`.
    """

    def __init__(self, name, label, interval, fetch, queue_, stop,
                 patience=WARN_AFTER, retry=RETRY, settle=0.0):
        super().__init__(daemon=True, name=name)
        self.label, self.interval, self.fetch = label, interval, fetch
        self.queue, self.stop = queue_, stop
        self.patience, self.retry, self.settle = patience, retry, settle
        self.failures, self.strikes = patience - 1, 0    # none has worked yet
        self.started = self.beat = time.monotonic()

    def run(self):
        while not self.stop.is_set():
            began = self.started = time.monotonic()
            try:
                payload, error = self.fetch()
            except Exception as fault:     # a fault in one source is not the end
                payload, error = None, "reading %s failed (%s)" % (
                    self.label, type(fault).__name__)
            if self.settle and time.monotonic() - began >= self.settle:
                self.strikes = 0           # it stayed up: wait the first time again
            self.started, self.beat = None, time.monotonic()
            self.queue.put((self.name, payload, error))
            self.strikes = self.strikes + 1 if error and payload is None else 0
            self.stop.wait(self.wait())

    def wait(self):
        """Seconds to wait before the next read."""
        if not self.strikes:
            return self.interval
        return min(self.interval, self.retry * 2 ** min(self.strikes - 1, 8))

    def failed(self, reason):
        self.failures += 1
        if self.failures == self.patience:
            emit_line("WARN: %s; still trying" % reason)

    def worked(self):
        """A read came back: say so if it had failed."""
        if self.failures >= self.patience:
            emit_line("%s: reading again" % self.label)
        self.failures = 0

    def check(self, now):
        """Warn if this thread died or its read never came back.

        A stream that has been up for `settle` since the warning is reading
        again, because its read only returns when the stream ends.
        """
        quiet = now - self.beat
        stuck = self.name != "events" and quiet > max(90.0, self.interval * STUCK_FACTOR)
        if self.failures < self.patience and (stuck or not self.is_alive()):
            self.failures = self.patience
            emit_line("WARN: %s: no completed read for %s" % (self.label, fmt_span(quiet)))
        elif self.settle and self.failures >= self.patience and self.is_alive() \
                and self.started and now - self.started >= self.settle:
            self.failures = 0
            emit_line("%s: reading again" % self.label)


def follow_events(runner, gem, queue_):
    """Queue each frame of `crystl events` until the stream ends: always an error."""
    lost = "; worker reports sent meanwhile may be missed"
    row = gem.get()
    if row is None:
        return None, "the Crystl event stream has no gem to follow" + lost
    runner.events = proc = runner.start(["crystl", "events", "--gem", row["id"],
                                         "--type", EVENT_TYPES])
    if proc is None:
        return None, "the Crystl event stream could not start" + lost
    with proc.stdout:
        for line in proc.stdout:
            frame = jload(line)
            if isinstance(frame, dict):
                queue_.put(("events", frame, None))
    runner.stop(proc)
    return None, "the Crystl event stream ended" + lost


def loop(watch, runner, readers, queue_, stop, state_path, gem):
    """Take each result the readers hand back, and keep an eye on them."""
    facts, changes = None, 0
    last_touch = last_frame = time.monotonic()
    while not stop.is_set() and output_open():
        now = time.monotonic()
        for reader in readers.values():
            reader.check(now)
        if changes >= SILENT_CHANGES and now - last_frame > SILENT_STREAM:
            changes, last_frame = 0, now
            runner.stop(runner.events)     # open but silent: its reader reconnects
        if gem.changed:                     # the stream is bound to the old id
            gem.changed = False
            runner.stop(runner.events)
        if now - last_touch > TOUCH_EVERY:
            last_touch = now
            os.utime(state_path, None)              # a quiet watch is still alive
        try:
            name, payload, error = queue_.get(timeout=TICK)
        except queue.Empty:
            continue
        if stop.is_set():                  # told to stop while waiting: not a fault
            break
        now = time.monotonic()
        if name == "events" and payload:
            changes, last_frame = 0, now
        if name == "shards" and payload:
            changes += facts is not None and payload[1] != facts
            facts = payload[1]
        if payload is not None:
            watch.apply(name, payload)
        if error:
            readers[name].failed(error)
        elif name != "events":             # a frame is not a completed read
            readers[name].worked()


# ----------------------------------------------------------------------- start


def start_line(workers, needs, unknown=False):
    if unknown:
        tail = "%d need a person" % needs if needs > 1 else \
            "1 needs a person" if needs == 1 else ""
        tail = (tail + "; " if tail else "") + "the cards could not be read"
    else:
        tail = ("nothing needs a person" if not needs else
                "1 needs a person" if needs == 1 else "%d need a person" % needs)
    return "watching the hand and %d worker%s; %s" % (
        workers, "" if workers == 1 else "s", tail)


def start_picture(watch, runner, checkout, grace):
    """Read the shards and cards once and print them: (the gem, cards read)."""
    gem = Gem(runner, checkout)
    snapshot, error = fetch_shards(runner, gem)
    if error or snapshot[0] is None:
        emit_line("WARN: %s" % (error or "no hand found; start the court"))
        return None, False
    watch.sources["shards"], lines = watch.plan_shards(snapshot)
    cards, error = fetch_cards(runner, gem)
    if cards is None:
        emit_line("WARN: %s" % error)
    else:
        watch.sources["cards"], more = watch.plan_cards(cards, grace)
        lines += more
    emit_line(start_line(len(snapshot[1]) - 1, watch.needs_person(cards is not None),
                         cards is None))
    for line in lines:
        emit_line(line)
    return gem, cards is not None


def run_watch(config, state, problem, state_path, runner, checkout, stop):
    """Print the start picture, then read the sources until told to stop."""
    watch = Watch(config, state, emit_line, lambda: save_state(state_path, state))
    if problem:
        emit_line("WARN: the state file %s; rebuilding it" % problem)
    gem, cards_ok = start_picture(watch, runner, checkout, CARD_GRACE)
    if gem is None:
        return 1
    save_state(state_path, state)

    queue_, reads = queue.Queue(), itertools.count()
    readers = [
        Reader("shards", "Crystl", SHARD_POLL, lambda: fetch_shards(runner, gem),
               queue_, stop),
        Reader("cards", "Crystl cards", CARD_POLL, lambda: fetch_cards(runner, gem),
               queue_, stop),
        Reader("github", "GitHub", GITHUB_POLL,
               lambda: fetch_github(runner, config, watch.sources.get("github")),
               queue_, stop),
        Reader("workflows", "GitHub workflows", GITHUB_POLL,
               lambda: fetch_workflows(runner, config, watch.sources.get("workflows"),
                                       deep=next(reads) % DEEP_EVERY == 0),
               queue_, stop),
        Reader("events", "Crystl events", STREAM_GAP,
               lambda: follow_events(runner, gem, queue_), queue_, stop,
               patience=1, retry=STREAM_RETRY, settle=STREAM_SETTLE)]
    if config["notes"]:
        readers.append(Reader("notes", "notes", NOTES_POLL,
                              lambda: fetch_notes(config["notes"], checkout),
                              queue_, stop))
    for reader in readers:
        if reader.name == "cards":        # the start read counts as its own
            reader.failures = 0 if cards_ok else reader.patience
        reader.start()
    try:
        loop(watch, runner, {reader.name: reader for reader in readers}, queue_, stop,
             state_path, gem)
    finally:
        stop.set()
        runner.stop_all()
        deadline = time.monotonic() + 2
        for reader in readers:
            reader.join(timeout=max(0.01, deadline - time.monotonic()))
    return 0


def run_once(runner, config, checkout):
    """Print everything open now and exit, leaving no lock and no state."""
    watch = Watch(config, fresh_state(), emit_line, lambda: None)
    if start_picture(watch, runner, checkout, grace=0)[0] is None:
        return 1
    snapshot, error = fetch_github(runner, config, {})
    if error:
        emit_line("WARN: %s" % error)
    if snapshot is not None:
        watch.apply("github", snapshot)
    workflows, error = fetch_workflows(runner, config, {})
    if error:
        emit_line("WARN: %s" % error)
    if workflows is not None:
        watch.apply("workflows", workflows)
    if snapshot is not None:
        for number in sorted(snapshot["prs"], key=int):
            pr = snapshot["prs"][number]
            if pr["ci"] != "fail" and not pr["held"]:   # else printed already
                emit_line("PR #%s CI: %s (%s)"
                          % (number, watch._outcome(pr), pr["title"]))
    return 0


def parse_args(argv):
    parser = argparse.ArgumentParser(
        prog="court-watch.py",
        description="Print what needs the maintainer, once, from Crystl and GitHub.")
    parser.add_argument("--once", action="store_true",
                        help="print everything open now, write nothing, and exit")
    for name in ("state", "lock"):
        parser.add_argument("--" + name, help="the %s file (default: "
                            "<checkout>/.crystl/court-watch.*)" % name)
    return parser.parse_args(argv)


def run(argv):
    stop, codes = threading.Event(), [0]

    def on_signal(signum, frame):
        codes.append(0 if signum == signal.SIGINT else 143)
        stop.set()

    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, on_signal)
    options = parse_args(argv)
    script_dir = os.path.dirname(os.path.abspath(__file__))
    checkout = find_checkout(script_dir)
    config_path = os.path.join(script_dir, CONFIG_NAME)
    config = load_config(config_path)
    runner = Runner(checkout)
    try:
        home = os.path.join(checkout, ".crystl")
        if not options.once:
            held, owner = take_lock(options.lock or os.path.join(home, LOCK_NAME))
            if held is None:                   # else held until this process ends
                emit_line("WARN: already running in this checkout as process %s"
                          % (clean(owner) or "unknown"))
                return 1
        if not os.path.exists(config_path):
            emit_line("no %s: watching no workflows and no notes" % CONFIG_NAME)
        if options.once:
            return run_once(runner, config, checkout)
        state_path = options.state or os.path.join(home, STATE_NAME)
        state, problem = load_state(state_path, config)
        return run_watch(config, state, problem, state_path, runner, checkout,
                         stop) or codes[-1]
    finally:
        runner.stop_all()


def main(argv):
    try:
        return run(argv)
    except (OutputClosed, KeyboardInterrupt):
        return 0
    except Exception as error:
        reason = error if isinstance(error, Fatal) else \
            "the watch failed (%s: %s)" % (type(error).__name__, clean(error, 300))
        try:
            emit_line("STOPPED: %s" % clean(reason, 400))
        except OutputClosed:
            pass
        return 2


if __name__ == "__main__":
    os._exit(main(sys.argv[1:]))
