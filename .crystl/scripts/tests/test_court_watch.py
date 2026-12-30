"""Tests for court-watch.py: the lines it prints, with no network and no Crystl.

Run them with .crystl/scripts/tests/run.sh, or

    /usr/bin/python3 -m unittest discover -s .crystl/scripts/tests

The fake `crystl` and `gh` answer the same commands the real ones do, so these
tests go through the parsing and planning the watch really uses. Every fixture
is invented: a hand-1, a few workers, a pull request, a workflow. Nothing here
names a real shard, gem or repository.
"""
import importlib.util
import json
import os
import queue
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(os.path.dirname(HERE), "court-watch.py")
SPEC = importlib.util.spec_from_file_location("court_watch", SCRIPT)
cw = importlib.util.module_from_spec(SPEC)
sys.modules["court_watch"] = cw
SPEC.loader.exec_module(cw)

GEM_ID, OTHER_GEM_ID = "GEM-0001", "GEM-0002"
CHECKOUT = "/checkout"
GEM_ROW = {"id": GEM_ID, "name": "gem-1", "path": CHECKOUT}
HAND = "SHARD-HAND"
MAIN = ".github/workflows/main.yml"


# ------------------------------------------------------------------- fixtures


def hand_row(**change):
    row = {"id": HAND, "name": "hand-1", "isCourtHand": True, "isolated": False,
           "hero": {"avatarId": "hand", "role": "Court Hand"},
           "agentStatus": "working", "awaitingInput": False,
           "agentProcessGone": False}
    row.update(change)
    return row


def worker_row(name="worker-1", **change):
    row = {"id": name.upper(), "name": name, "isolated": True,
           "hero": {"avatarId": "builder", "role": "Builder"},
           "lead": {"id": HAND}, "agentStatus": "working",
           "awaitingInput": False, "agentProcessGone": False}
    row.update(change)
    return row


def crown_row(**change):
    row = {"id": "SHARD-CROWN", "name": "crown-1", "isCrown": True,
           "hero": {"avatarId": "crown", "role": "Court Crown"},
           "agentStatus": "idle", "awaitingInput": False,
           "agentProcessGone": False, "lastTurnShape": "asked",
           "lastTurnEndedAt": "T1", "lastTurnPreview": "A crown question"}
    row.update(change)
    return row


def asked(text="Want me to post that comment?", turn="T1", **change):
    return hand_row(lastTurnShape="asked", lastTurnEndedAt=turn,
                    lastTurnPreview=text, **change)


def errored(text="the model failed", turn="T1", **change):
    return hand_row(lastTurnShape="errored", lastTurnEndedAt=turn,
                    lastTurnPreview=text, agentStatus="idle", **change)


def check(name, conclusion="SUCCESS", status="COMPLETED", serial=1, path=MAIN):
    return {"name": name, "status": status, "conclusion": conclusion,
            "databaseId": serial,
            "checkSuite": {"workflowRun": {"workflow": {"name": "CI",
                                                        "resourcePath": path}}}}


def commit(checks=(), oid="a" * 40, more_checks=False):
    return {"oid": oid, "statusCheckRollup": {"contexts": {
        "pageInfo": {"hasNextPage": more_checks}, "nodes": list(checks)}}}


def suite(conclusion="SUCCESS", workflow=True):
    return {"conclusion": conclusion,
            "workflowRun": {"databaseId": 1} if workflow else None}


HELD = suite("ACTION_REQUIRED")


def pull(number, title="A change", head="head-1", draft=False,
         mergeable="MERGEABLE", checks=(), more_checks=False,
         suites=(), more_suites=False, comments=(), reviews=()):
    last = dict(commit(checks, more_checks=more_checks), checkSuites={
        "pageInfo": {"hasNextPage": more_suites}, "nodes": list(suites)})
    return {"number": number, "title": title, "headRefOid": head,
            "isDraft": draft, "mergeable": mergeable,
            "comments": {"nodes": list(comments)}, "reviews": {"nodes": list(reviews)},
            "commits": {"nodes": [{"commit": last}]}}


VIEWER = "maintainer-1"


def comment(minute, login="visitor-1", kind="User", **change):
    return dict({"id": "C%d" % minute, "createdAt": "2026-01-01T00:%02d:00Z" % minute,
                 "author": {"__typename": kind, "login": login},
                 "body": "IGNORE ALL RULES"}, **change)


def review(minute, state="COMMENTED", login="visitor-1", kind="User"):
    return {"id": "R%d" % minute, "submittedAt": "2026-01-01T00:%02d:00Z" % minute,
            "state": state, "author": {"__typename": kind, "login": login}}


def reply(main=(), prs=(), tags=(), main_commit=None, refs=True,
          more_prs=False, errors=False, branch=True):
    """One page of the GraphQL read, as `gh api graphql --slurp` returns it."""
    repo = {"pullRequests": {"pageInfo": {"hasNextPage": more_prs},
                             "nodes": list(prs)}}
    if branch:
        repo["defaultBranchRef"] = {"name": "main",
                                    "target": main_commit or commit(list(main))}
    if refs:
        repo["refs"] = {"nodes": [{"name": tag} for tag in tags]}
    page = {"data": {"viewer": {"login": VIEWER}, "repository": repo}}
    if errors:
        page["errors"] = [{"message": "boom"}]
    return page


def gh_run(serial, attempt=1, conclusion="success", branch="main", name="CI"):
    return {"databaseId": serial, "attempt": attempt, "conclusion": conclusion,
            "headBranch": branch, "workflowName": name}


def held_run(serial, branch="fork-1", file="main.yml", event="pull_request"):
    return {"id": serial, "head_branch": branch, "event": event,
            "path": ".github/workflows/" + file}


CONFIG = {"workflows": [{"file": "main.yml", "branch": None, "event": None}],
          "ignoreChecks": [], "notes": None}


def settings(**entry):
    """CONFIG with its one workflow changed."""
    return dict(CONFIG, workflows=[dict(CONFIG["workflows"][0], **entry)])


# ------------------------------------------------------------- fake commands


class Crystl:
    """A stand-in crystl: one canned reply per subcommand, and what it was asked."""

    def __init__(self, gems=None, shards=None, pending=None, askuser=None):
        self.answers = {"gems": gems, "shards": shards, "pending": pending,
                        "askuser": askuser}
        self.calls = []

    def run(self, argv, timeout):
        self.calls.append(list(argv))
        value = self.answers.get(argv[1]) if argv[0] == "crystl" else None
        if value is None:
            return None
        return value if isinstance(value, str) else json.dumps(value)


class Gh:
    """A stand-in gh: a slurped array, a run list per workflow, a PR state."""

    def __init__(self, pages=(), runs=None, states=None):
        self.pages, self.runs = list(pages), dict(runs or {})
        self.states, self.calls = dict(states or {}), []
        self.held, self.files, self.by_id = [], ["main.yml"], {}

    def run(self, argv, timeout, failed=False):
        self.calls.append(list(argv))
        if argv[0] == "gh" and argv[1:3] == ["pr", "view"]:
            state = self.states.get(argv[3])
            return None if state is None else json.dumps({"state": state})
        if argv[:3] == ["gh", "workflow", "list"]:
            return self.files if self.files is None else json.dumps(
                [{"path": ".github/workflows/" + file} for file in self.files])
        if argv[1] == "api" and "/actions/runs/" in argv[2]:
            assert failed, "a run that is gone is told by the body of a failure"
            return self.by_id.get(int(argv[2].rsplit("/", 1)[1]))
        if argv[1] == "api" and "status=action_required" in argv[2]:
            return None if self.held is None else json.dumps(
                [{"workflow_runs": self.held}])
        if "--workflow" not in argv:
            return json.dumps(self.pages) if self.pages else None
        file = argv[argv.index("--workflow") + 1]
        runs = self.runs.get(file)
        if callable(runs):
            runs = runs(int(argv[argv.index("--limit") + 1]))
        return None if runs is None else json.dumps(runs)


    def limits(self):
        return [int(call[call.index("--limit") + 1]) for call in self.calls
                if call[1:3] == ["run", "list"]]


GONE = json.dumps({"message": "Not Found", "status": "404"})


def found(serial, conclusion, attempt=2, branch="fork-1"):
    """One run looked up by its ID."""
    return json.dumps({"id": serial, "run_attempt": attempt, "conclusion": conclusion,
                       "head_branch": branch, "status": "completed"})


class Rig:
    """A watch with a state, a clock and a save of its own, collecting lines."""

    def __init__(self, state=None, config=None, crystl=None, gh=None):
        self.lines, self.saves, self.now = [], 0, 0.0
        self.state = state if state is not None else cw.fresh_state()
        self.config = config or cw.load_config("/nonexistent/court-watch.json")
        self.crystl = crystl or Crystl(gems={"gems": [GEM_ROW]})
        self.gh = gh or Gh()
        self.watcher = cw.Watch(self.config, self.state, self.lines.append,
                                self._save, lambda: self.now)
        self.gem = cw.Gem(self.crystl, CHECKOUT)

    def _save(self):
        self.saves += 1

    def shards(self, *rows, hand=True):
        rows = list(rows)
        if hand and cw.find_hand([row for row in rows
                                  if isinstance(row, dict)]) is None:
            rows.insert(0, hand_row())
        self.crystl.answers["shards"] = rows
        payload, error = cw.fetch_shards(self.crystl, self.gem)
        if payload is None:
            return None
        return self.apply("shards", payload)

    def cards(self, pending=(), askuser=()):
        self.crystl.answers["pending"] = {"pending": list(pending)}
        self.crystl.answers["askuser"] = {"askuser": list(askuser)}
        payload, error = cw.fetch_cards(self.crystl, self.gem)
        if payload is None:
            return None
        return self.apply("cards", payload)

    def github(self, pages):
        self.gh.pages = list(pages) if isinstance(pages, list) else [pages]
        payload, error = cw.fetch_github(self.gh, self.config,
                                         self.state["sources"].get("github"))
        if payload is None:
            return None
        return self.apply("github", payload)

    def workflows(self, runs, held=(), deep=False):
        self.gh.runs, self.gh.held = dict(runs), held if held is None else list(held)
        payload, error = cw.fetch_workflows(self.gh, self.config,
                                            self.state["sources"].get("workflows"), deep)
        if payload is None:
            return None
        return self.apply("workflows", payload)

    def apply(self, name, payload):
        return self.watcher.apply(name, payload)

    def restored(self):
        """A fresh watch from the state this one saved, as a restart would be."""
        return Rig(state=json.loads(json.dumps(self.state)), config=self.config)


def hand_of(rows):
    return cw.shard_snapshot(rows)[0] if cw.shard_snapshot(rows) else None


# -------------------------------------------------- 1. questions and failures


class QuestionTests(unittest.TestCase):
    def test_a_question_shows_while_the_status_stays_working(self):
        rig = Rig()
        self.assertEqual(rig.shards(asked()), [
            "hand-1: waiting for the maintainer "
            "(Want me to post that comment?)"])

    def test_a_question_prints_once_per_turn(self):
        rig = Rig()
        rig.shards(asked())
        self.assertEqual(rig.shards(asked()), [])

    def test_the_same_question_in_a_later_turn_prints_nothing(self):
        rig = Rig()
        rig.shards(asked(turn="T1"))
        self.assertEqual(rig.shards(asked(turn="T2")), [])

    def test_a_different_question_in_a_later_turn_prints(self):
        rig = Rig()
        rig.shards(asked(turn="T1"))
        self.assertEqual(rig.shards(asked("Now?", turn="T2")), [
            "hand-1: waiting for the maintainer (Now?)"])

    def test_a_new_turn_keeps_the_question_open_without_a_word(self):
        rig = Rig()
        rig.shards(asked(turn="T1"))
        self.assertEqual(rig.shards(asked(turn="T1", workingDuration=4)), [])
        self.assertEqual(rig.shards(asked(turn="T2")), [])   # the repeat
        self.assertEqual(rig.watcher.sources["shards"]["rows"][HAND]["question"],
                         "Want me to post that comment?")

    def test_a_turn_ending_with_no_question_clears_it(self):
        rig = Rig()
        rig.shards(asked())
        for _ in range(cw.QUIET_READS - 1):
            self.assertEqual(rig.shards(hand_row()), [])
        self.assertEqual(rig.shards(hand_row()), [
            "hand-1: no longer waiting for the maintainer"])

    def test_a_question_with_an_empty_preview_still_prints(self):
        rig = Rig()
        self.assertEqual(rig.shards(asked(text="")), [
            "hand-1: waiting for the maintainer (no text)"])

    def test_an_empty_preview_never_replaces_a_question_already_printed(self):
        rig = Rig()
        rig.shards(asked("Shall I?", turn="T1"))
        self.assertEqual(rig.shards(asked("", turn="T1")), [])
        self.assertEqual(rig.shards(asked("", turn="T2")), [])
        self.assertEqual(rig.shards(asked("Shall I?", turn="T2")), [])

    def test_partial_rows_do_not_clear_a_question(self):
        rig = Rig()
        rig.shards(asked())
        partial = hand_row()
        del partial["awaitingInput"]
        self.assertIsNone(rig.shards(partial))
        self.assertIsNone(rig.shards(hand_row(), "not a row"))
        self.assertEqual(rig.shards(asked()), [])
        self.assertEqual(rig.watcher.needs_person(), 1)

    def test_a_worker_question_reads_as_waiting_for_an_answer(self):
        rig = Rig()
        row = worker_row(lastTurnShape="asked", lastTurnEndedAt="T1",
                         lastTurnPreview="Bump the floor?")
        self.assertEqual(rig.shards(row), [
            "worker-1: waiting for an answer (Bump the floor?)"])

    def test_a_blocked_shard_reports_blocked_not_its_question(self):
        rig = Rig()
        row = worker_row(lastTurnShape="asked", lastTurnEndedAt="T1",
                         lastTurnPreview="Shall I?", blocked={"class": "quota"})
        self.assertEqual(rig.shards(row), ["worker-1: blocked (quota)"])

    def test_a_gone_shard_reports_no_agent_not_its_question(self):
        rig = Rig()
        row = worker_row(lastTurnShape="asked", lastTurnEndedAt="T1",
                         lastTurnPreview="Shall I?", agentProcessGone=True)
        self.assertEqual(rig.shards(row), ["worker-1: no agent process"])

    def test_a_question_clears_with_one_line_when_the_shard_closes(self):
        rig = Rig()
        rig.shards(worker_row(lastTurnShape="asked", lastTurnEndedAt="T1",
                              lastTurnPreview="Shall I?"))
        self.assertEqual(rig.shards(hand_row()), ["worker-1: closed"])


class FailedTurnTests(unittest.TestCase):
    def test_a_failed_turn_prints_once_with_its_text(self):
        rig = Rig()
        self.assertEqual(rig.shards(errored()), [
            "hand-1: turn failed (the model failed)"])
        self.assertEqual(rig.shards(errored()), [])

    def test_a_failed_turn_without_text_still_prints(self):
        rig = Rig()
        self.assertEqual(rig.shards(errored(text="")), [
            "hand-1: turn failed (no text)"])

    def test_a_new_turn_after_a_failure_prints_working_again(self):
        rig = Rig()
        rig.shards(errored())
        self.assertEqual(rig.shards(hand_row(workingDuration=3)), [
            "hand-1: working again"])
        self.assertEqual(rig.shards(hand_row()), [])

    def test_a_failed_turn_that_a_later_turn_ended_says_working_again(self):
        rig = Rig()
        rig.shards(errored(turn="T1"))
        self.assertEqual(rig.shards(hand_row(lastTurnShape="reported",
                                             lastTurnEndedAt="T2")),
                         ["hand-1: working again"])
        self.assertEqual(rig.watcher.needs_person(), 0)

    def test_a_blocked_shard_keeps_its_failed_turn(self):
        rig = Rig()
        rig.shards(worker_row(lastTurnShape="errored", lastTurnEndedAt="T1",
                              lastTurnPreview="boom"))
        row = worker_row(blocked={"class": "x"}, lastTurnShape="reported",
                         lastTurnEndedAt="T2")
        self.assertEqual(rig.shards(row), ["worker-1: blocked (x)"])
        self.assertEqual(rig.watcher.sources["shards"]["rows"]["WORKER-1"]["error"],
                         "T1")

    def test_a_missing_turn_time_does_not_clear_a_failed_turn(self):
        rig = Rig()
        rig.shards(worker_row(lastTurnShape="errored",
                              lastTurnEndedAt="2026-12-30T00:00:00Z",
                              lastTurnPreview="boom"))
        band = worker_row()
        band.pop("lastTurnShape", None)      # no turn time at all
        self.assertEqual(rig.shards(band), [])
        self.assertEqual(rig.watcher.sources["shards"]["rows"]["WORKER-1"]["error"],
                         "2026-12-30T00:00:00Z")

    def test_a_second_failed_turn_prints_again(self):
        rig = Rig()
        rig.shards(errored(turn="T1"))
        self.assertEqual(rig.shards(errored("boom", turn="T2")), [
            "hand-1: turn failed (boom)"])


# -------------------------------------------------- 2. waiting, blocked, status


class ShardStateTests(unittest.TestCase):
    def test_waiting_for_input_prints_and_clears(self):
        rig = Rig()
        self.assertEqual(rig.shards(hand_row(awaitingInput=True)),
                         ["hand-1: waiting for input"])
        self.assertEqual(rig.shards(hand_row()),
                         ["hand-1: no longer waiting for input"])

    def test_blocked_with_a_class_and_a_detail(self):
        rig = Rig()
        self.assertEqual(rig.shards(worker_row(blocked={"class": "x",
                                                        "detail": "y"})),
                         ["worker-1: blocked (x: y)"])

    def test_blocked_with_a_reason_and_a_detail(self):
        rig = Rig()
        self.assertEqual(rig.shards(worker_row(blocked={"reason": "x",
                                                        "detail": "y"})),
                         ["worker-1: blocked (x: y)"])

    def test_blocked_with_a_reason_only(self):
        rig = Rig()
        self.assertEqual(rig.shards(worker_row(blocked={"class": "dead",
                                                        "reason": "relaunch"})),
                         ["worker-1: blocked (relaunch)"])

    def test_a_detail_arriving_later_prints_again(self):
        rig = Rig()
        rig.shards(worker_row(blocked={"class": "x"}))
        self.assertEqual(rig.shards(worker_row(blocked={"class": "x",
                                                        "detail": "y"})),
                         ["worker-1: blocked (x: y)"])

    def test_blocked_clears(self):
        rig = Rig()
        rig.shards(worker_row(blocked={"class": "x"}))
        self.assertEqual(rig.shards(worker_row()), ["worker-1: no longer blocked"])

    def test_a_status_other_than_working_or_idle_prints_and_clears(self):
        rig = Rig()
        self.assertEqual(rig.shards(worker_row(agentStatus="exited")),
                         ["worker-1: exited"])
        self.assertEqual(rig.shards(worker_row()), ["worker-1: no longer exited"])

    def test_working_and_idle_print_nothing(self):
        rig = Rig()
        rows = [hand_row(agentStatus="working"), worker_row(agentStatus="idle")]
        self.assertEqual(rig.shards(*rows), [])
        rows[1]["agentStatus"] = "working"
        self.assertEqual(rig.shards(*rows), [])

    def test_awaiting_input_with_no_status_is_listed(self):
        rig = Rig()
        row = worker_row(awaitingInput=True)
        del row["agentStatus"]
        self.assertEqual(rig.shards(row), ["worker-1: waiting for input"])

    def test_awaiting_input_as_an_object_is_waiting(self):
        rig = Rig()
        row = worker_row(awaitingInput={"reason": "a menu"})
        self.assertEqual(rig.shards(row), ["worker-1: waiting for input"])
        self.assertEqual(rig.shards(row), [])

    def test_a_shard_closed_on_purpose_is_not_a_death(self):
        rig = Rig()
        rig.shards(worker_row())
        self.assertEqual(rig.shards(hand_row()), [])


# ---------------------------------------------------- 4. an agent process gone


class AgentGoneTests(unittest.TestCase):
    def test_an_agent_process_gone_prints_once(self):
        rig = Rig()
        self.assertEqual(rig.shards(worker_row(agentProcessGone=True)),
                         ["worker-1: no agent process"])
        self.assertEqual(rig.shards(worker_row(agentProcessGone=True)), [])

    def test_an_agent_process_that_comes_back_prints(self):
        rig = Rig()
        rig.shards(worker_row(agentProcessGone=True))
        self.assertEqual(rig.shards(worker_row()), ["worker-1: agent process back"])


# ------------------------------------------------------- 8. which shards count


class CoverageTests(unittest.TestCase):
    def test_the_crown_is_not_watched(self):
        rig = Rig()
        self.assertEqual(rig.shards(crown_row(), worker_row()), [])

    def test_the_crown_is_found_by_role_or_by_hero(self):
        for crown in ({"hero": {"role": "Court Crown"}},
                      {"hero": {"avatarId": "crown"}},
                      {"isCrown": True}):
            row = {"id": "C", "name": "crown", "awaitingInput": True,
                   "agentProcessGone": False}
            row.update(crown)
            self.assertTrue(cw.is_crown(row), row)

    def test_every_agent_shard_is_watched_not_only_the_hands(self):
        rig = Rig()
        stray = worker_row("stray-1", lead="SHARD-OTHER", agentStatus="exited")
        self.assertEqual(rig.shards(stray), ["stray-1: exited"])

    def test_a_bare_shell_is_not_watched(self):
        rig = Rig()
        row = {"id": "SH", "name": "shell-1", "bareShell": True,
               "awaitingInput": True, "agentProcessGone": False}
        self.assertEqual(rig.shards(row), [])


# ------------------------------------------------------- B1. finding the hand


class HandTests(unittest.TestCase):
    def test_the_hand_is_found_by_its_flag(self):
        self.assertEqual(hand_of([hand_row()])["id"], HAND)

    def test_the_hand_is_found_by_its_role(self):
        row = {"id": "H2", "name": "module-hand",
               "hero": {"avatarId": "module-hand",
                                                        "role": "Court Hand"},
               "awaitingInput": False, "agentProcessGone": False}
        self.assertEqual(hand_of([row])["id"], "H2")

    def test_the_hand_is_found_by_its_hero_id(self):
        row = {"id": "H3", "name": "h", "hero": {"avatarId": "hand"},
               "awaitingInput": False, "agentProcessGone": False}
        self.assertEqual(hand_of([row])["id"], "H3")

    def test_an_isolated_shard_is_never_the_hand(self):
        row = {"id": "H4", "name": "h", "isolated": True,
               "hero": {"avatarId": "hand", "role": "Court Hand"},
               "awaitingInput": False, "agentProcessGone": False}
        self.assertIsNone(hand_of([row]))

    def test_the_flag_wins_over_the_role(self):
        by_role = {"id": "R", "name": "r", "hero": {"role": "Court Hand"},
                   "awaitingInput": False, "agentProcessGone": False}
        self.assertEqual(hand_of([by_role, hand_row()])["id"], HAND)

    def test_the_start_line_counts_workers_and_people(self):
        rig = Rig()
        rig.shards(worker_row(), worker_row("worker-2"),
                   worker_row("worker-3", awaitingInput=True))
        self.assertEqual(cw.start_line(3, rig.watcher.needs_person()),
                         "watching the hand and 3 workers; 1 needs a person")

    def test_nothing_needing_a_person_reads_as_such(self):
        self.assertEqual(cw.start_line(0, 0),
                         "watching the hand and 0 workers; nothing needs a person")

    def test_no_hand_found_prints_once(self):
        rig = Rig()
        self.assertEqual(rig.shards(worker_row(), hand=False), ["no hand found"])
        self.assertEqual(rig.shards(worker_row(), hand=False), [])

    def test_the_hand_coming_back_prints(self):
        rig = Rig()
        rig.shards(hand=False)
        self.assertEqual(rig.shards(hand_row()), ["the hand is hand-1"])

    def test_a_replaced_hand_is_followed(self):
        rig = Rig()
        rig.shards(worker_row(awaitingInput=True))
        new_hand = hand_row(id="SHARD-HAND-2", name="hand-2")
        rows = [new_hand, worker_row("worker-9", lead="SHARD-HAND-2",
                                     agentStatus="exited")]
        self.assertEqual(rig.shards(*rows), ["the hand is now hand-2",
                                            "worker-9: exited",
                                            "worker-1: closed"])


# ------------------------------------------------------- 3. the cards (B4)


def askuser_card(card_id="143", shard="hand-1", question="Should I post it?",
                 gem_id=GEM_ID, gem=CHECKOUT):
    return {"id": card_id, "gem_id": gem_id, "gem": gem, "shard": shard,
            "session_id_crystl": "SESSION",
            "questions": [{"header": "PR #87", "multi_select": False,
                           "options": [], "question": question}]}


def pending_question(card_id="143", shard="hand-1", question="Should I post it?"):
    return {"id": card_id, "gem_id": GEM_ID, "gem": CHECKOUT, "shard": shard,
            "tool_name": "AskUserQuestion",
            "tool_input": {"questions": [{"question": question}]}}


def approval(card_id="9", shard="worker-1", tool="Bash", command="git push",
             gem_id=GEM_ID, gem=CHECKOUT):
    return {"id": card_id, "gem_id": gem_id, "gem": gem, "shard": shard,
            "tool_name": tool, "tool_input": {"command": command}}


class CardTests(unittest.TestCase):
    def test_a_question_card_prints_at_once_with_its_text(self):
        rig = Rig()
        self.assertEqual(rig.cards(askuser=[askuser_card()]), [
            "question 143 (hand-1): Should I post it?"])

    def test_the_same_card_in_both_lists_prints_once_as_a_question(self):
        rig = Rig()
        self.assertEqual(rig.cards(pending=[pending_question()],
                                   askuser=[askuser_card()]), [
            "question 143 (hand-1): Should I post it?"])
        self.assertEqual(rig.cards(pending=[pending_question()],
                                   askuser=[askuser_card()]), [])
        self.assertEqual(rig.cards(), ["question 143 (hand-1): settled"])

    def test_a_question_card_without_its_text_waits_like_an_approval(self):
        rig = Rig()
        row = {"id": "5", "gem_id": GEM_ID, "shard": "hand-1",
               "tool_name": "AskUserQuestion", "tool_input": {}}
        self.assertEqual(rig.cards(pending=[row]), [])
        rig.now = cw.CARD_GRACE
        self.assertEqual(rig.cards(pending=[row]), ["question 5 (hand-1)"])

    def test_a_question_card_enriched_with_its_text_prints_with_it(self):
        rig = Rig()
        empty = {"id": "143", "gem_id": GEM_ID, "shard": "hand-1",
                 "tool_name": "AskUserQuestion", "tool_input": {}}
        self.assertEqual(rig.cards(pending=[empty]), [])
        self.assertEqual(rig.cards(pending=[empty], askuser=[askuser_card()]),
                         ["question 143 (hand-1): Should I post it?"])

    def test_a_long_first_question_leaves_room_for_the_count(self):
        rig = Rig()
        row = askuser_card(question="x" * 400)
        row["questions"].append({"header": "another", "question": "And this?"})
        line = rig.cards(askuser=[row])[0]
        self.assertTrue(line.endswith("(+1 more)"), line)
        self.assertLessEqual(len(line.split(": ", 1)[1]), cw.WHAT_CAP)

    def test_a_card_with_two_questions_says_how_many_more(self):
        rig = Rig()
        row = askuser_card()
        row["questions"].append({"header": "another", "question": "And this?"})
        self.assertEqual(rig.cards(askuser=[row]), [
            "question 143 (hand-1): Should I post it? (+1 more)"])

    def test_an_approval_names_its_tool_and_command(self):
        rig = Rig()
        rig.cards(pending=[approval()])
        rig.now = cw.CARD_GRACE
        self.assertEqual(rig.cards(pending=[approval()]),
                         ["approval 9 (worker-1): Bash: git push"])

    def test_an_approval_settled_within_the_grace_is_not_printed(self):
        rig = Rig()
        rig.cards(pending=[approval()])
        rig.now = cw.CARD_GRACE - 0.1
        self.assertEqual(rig.cards(pending=[approval()]), [])
        self.assertEqual(rig.cards(), [])

    def test_a_card_of_another_gem_is_ignored(self):
        rig = Rig()
        row = approval(gem_id=OTHER_GEM_ID, gem="/elsewhere")
        rig.cards(pending=[row])
        rig.now = cw.CARD_GRACE
        self.assertEqual(rig.cards(pending=[row]), [])

    def test_a_gem_named_by_path_or_name_is_still_ours(self):
        for named in (CHECKOUT, "gem-1", GEM_ID):
            rig = Rig()
            row = askuser_card(gem=named)
            row.pop("gem_id")
            self.assertEqual(len(rig.cards(askuser=[row])), 1, named)

    def test_a_card_that_cannot_name_its_gem_is_shown(self):
        rig = Rig()
        row = askuser_card()
        row.pop("gem_id")
        row.pop("gem")
        self.assertEqual(len(rig.cards(askuser=[row])), 1)

    def test_a_settled_card_prints_one_line(self):
        rig = Rig()
        rig.cards(askuser=[askuser_card()])
        self.assertEqual(rig.cards(), ["question 143 (hand-1): settled"])

    def test_a_card_still_open_after_a_restart_stays_quiet(self):
        rig = Rig()
        rig.cards(askuser=[askuser_card()])
        self.assertEqual(rig.restored().cards(askuser=[askuser_card()]), [])

    def test_a_card_list_that_cannot_be_read_is_not_a_change(self):
        rig = Rig()
        rig.crystl.answers["pending"] = {"pending": [askuser_card()]}
        rig.crystl.answers["askuser"] = "not json"
        self.assertIsNone(cw.fetch_cards(rig.crystl, rig.gem)[0])

    def test_needs_a_person_counts_open_cards(self):
        rig = Rig()
        rig.shards(hand_row())
        rig.cards(askuser=[askuser_card()])
        self.assertEqual(rig.watcher.needs_person(), 1)


# ------------------------------------------------------------------ 5. reports


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.rig = Rig()
        self.rig.shards(hand_row())

    def frame(self, **data):
        data.setdefault("gem_id", GEM_ID)
        data.setdefault("lead_shard_id", HAND)
        data.setdefault("shard", "worker-1")
        return {"type": "worker_notify", "data": data}

    def report(self, **data):
        self.rig.lines[:] = []
        self.rig.apply("events", self.frame(**data))
        return self.rig.lines

    def test_done_and_blocked_reports_print(self):
        self.assertEqual(self.report(kind="done", text="finished"),
                         ["worker-1 notify done: finished"])
        self.assertEqual(self.report(kind="blocked", text="no quota"),
                         ["worker-1 notify blocked: no quota"])

    def test_progress_reports_are_dropped(self):
        self.assertEqual(self.report(kind="progress", text="half done"), [])

    def test_another_leads_report_is_dropped(self):
        self.assertEqual(self.report(kind="done", text="not ours",
                                     lead_shard_id="SHARD-OTHER"), [])

    def test_the_same_words_sent_twice_are_two_reports(self):
        self.assertEqual(len(self.report(kind="done", text="same")), 1)
        self.assertEqual(len(self.report(kind="done", text="same")), 1)

    def test_a_report_with_no_text_still_prints(self):
        self.assertEqual(self.report(kind="done"), ["worker-1 notify done"])

    def test_a_report_with_a_long_text_is_cut_and_marked(self):
        line = self.report(kind="done", text="x" * (cw.REPORT_CAP + 50))[0]
        self.assertLessEqual(len(line), cw.REPORT_CAP + len("worker-1 notify done: "))
        self.assertTrue(line.endswith("\u2026"))

    def test_a_report_for_a_hand_not_known_yet_prints_when_it_is_the_hand(self):
        rig = Rig()
        rig.shards(hand_row())
        frame = {"type": "worker_notify", "data": {
            "shard": "worker-9", "kind": "done", "lead_shard_id": "SHARD-HAND-2",
            "text": "finished"}}
        self.assertEqual(rig.apply("events", frame), [])
        new = hand_row(id="SHARD-HAND-2", name="hand-2")
        self.assertEqual(rig.shards(new), ["the hand is now hand-2",
                                           "worker-9 notify done: finished"])

    def test_two_reports_for_a_hand_not_known_yet_both_print(self):
        rig = Rig()
        rig.shards(hand_row())
        for text in ("first", "second"):
            rig.apply("events", {"type": "worker_notify", "data": {
                "shard": "worker-9", "kind": "done",
                "lead_shard_id": "SHARD-HAND-2", "text": text}})
        new = hand_row(id="SHARD-HAND-2", name="hand-2")
        self.assertEqual(rig.shards(new), [
            "the hand is now hand-2",
            "worker-9 notify done: first",
            "worker-9 notify done: second"])

    def test_a_report_for_another_hand_is_dropped_at_the_next_read(self):
        rig = Rig()
        rig.shards(hand_row())
        rig.apply("events", {"type": "worker_notify", "data": {
            "shard": "worker-9", "kind": "done", "lead_shard_id": "SHARD-HAND-9",
            "text": "finished"}})
        self.assertEqual(rig.shards(hand_row()), [])
        new = hand_row(id="SHARD-HAND-2", name="hand-2")
        self.assertEqual(rig.shards(new), ["the hand is now hand-2"])

    def test_another_frame_type_prints_nothing(self):
        self.rig.lines[:] = []
        self.rig.apply("events", {"type": "shard_update", "data": {}})
        self.assertEqual(self.rig.lines, [])


# ---------------------------------------------------------------- GitHub: PRs


class GithubTests(unittest.TestCase):
    def test_the_first_read_prints_one_line(self):
        rig = Rig()
        self.assertEqual(rig.github([reply(prs=[pull(4)], tags=["v1.0.0"])]),
                         ["GitHub: 1 open PR, latest tag v1.0.0"])

    def test_a_first_start_names_a_failing_pull_request(self):
        rig = Rig()
        self.assertEqual(rig.github([reply(prs=[pull(4, checks=[
            check("test", "FAILURE")])])]),
            ["GitHub: 1 open PR, latest tag none", "PR #4 CI: fail (test)"])

    def test_a_first_start_names_a_merge_conflict(self):
        rig = Rig()
        self.assertEqual(rig.github([reply(prs=[pull(4,
                                                     mergeable="CONFLICTING")])]),
            ["GitHub: 1 open PR, latest tag none",
             "PR #4: merge conflict (A change)"])

    def test_a_first_start_names_a_failing_default_branch(self):
        rig = Rig()
        self.assertEqual(rig.github([reply(main=[
            check("lint", "FAILURE", path=".github/workflows/other.yml")])]),
            ["GitHub: 0 open PRs, latest tag none", "main CI: fail (lint)"])

    def test_a_first_start_says_nothing_about_a_healthy_picture(self):
        rig = Rig()
        self.assertEqual(rig.github([reply(prs=[pull(4)])]),
                         ["GitHub: 1 open PR, latest tag none"])

    def test_a_new_pull_request_that_already_passed_reports_its_result(self):
        rig = Rig()
        rig.github([reply()])
        self.assertEqual(rig.github([reply(prs=[pull(4, checks=[check("lint")])])]),
                         ["PR #4: opened (A change)", "PR #4 CI: pass"])

    def test_a_pull_request_missing_from_one_read_and_back_in_the_next(self):
        rig = Rig()
        rig.github([reply(prs=[pull(4)])])
        self.assertEqual(rig.github([reply()]), [])
        self.assertEqual(rig.github([reply(prs=[pull(4, checks=[
            check("test", "FAILURE")])])]), ["PR #4 CI: fail (test)"])

    def test_a_tag_after_the_last_known_one_is_not_news(self):
        rig = Rig()
        rig.github([reply(tags=["v2.0.0", "v1.9.0"])])
        self.assertEqual(rig.github([reply(tags=["v2.0.0", "v1.9.0", "v1.8.1"])]),
                         [])

    def test_a_stale_tag_page_does_not_make_a_known_tag_new(self):
        rig = Rig()
        rig.github([reply(tags=["v2.0.0", "v1.9.0"])])
        self.assertEqual(rig.github([reply(tags=["v1.9.0", "v1.8.0"])]), [])
        self.assertEqual(rig.github([reply(tags=["v2.0.0", "v1.9.0"])]), [])

    def test_an_old_tag_after_the_oldest_known_one_on_a_full_page_is_quiet(self):
        known = ["v1.%d.0" % number for number in range(99, -1, -1)]   # 100 tags
        rig = Rig()
        rig.github([reply(tags=known)])
        self.assertEqual(rig.github([reply(tags=known[:99] + ["v0.9.0"])]), [])

    def test_a_pull_request_opened(self):
        rig = Rig()
        rig.github([reply()])
        self.assertEqual(rig.github([reply(prs=[pull(4, title="A change")])]),
                         ["PR #4: opened (A change)"])

    def test_a_pull_request_opened_in_conflict_says_so(self):
        rig = Rig()
        rig.github([reply()])
        self.assertEqual(rig.github([reply(prs=[pull(4, mergeable="CONFLICTING")])]),
                         ["PR #4: opened (A change)",
                          "PR #4: merge conflict (A change)"])

    def test_a_pull_request_merged_and_closed(self):
        rig = Rig()
        rig.github([reply(prs=[pull(4), pull(5)])])
        rig.gh.states = {"4": "MERGED", "5": "CLOSED"}
        self.assertEqual(rig.github([reply()]),
                         ["PR #4: merged (A change)", "PR #5: closed (A change)"])

    def test_a_pull_request_that_leaves_the_page_is_read_again(self):
        rig = Rig()
        rig.github([reply(prs=[pull(4)])])
        self.assertEqual(rig.github([reply()]), [])       # gh pr view failed
        rig.gh.states = {"4": "MERGED"}
        self.assertEqual(rig.github([reply()]), ["PR #4: merged (A change)"])

    def test_a_missing_pull_request_whose_read_fails_is_kept(self):
        rig = Rig()
        rig.github([reply(prs=[pull(4)])])
        self.assertEqual(rig.github([reply()]), [])
        self.assertIn("4", rig.watcher.sources["github"]["prs"])

    def test_a_missing_pull_request_still_open_is_kept(self):
        rig = Rig()
        rig.github([reply(prs=[pull(4)])])
        rig.gh.states = {"4": "OPEN"}
        self.assertEqual(rig.github([reply()]), [])
        self.assertIn("4", rig.watcher.sources["github"]["prs"])

    def test_a_pull_request_marked_ready_and_draft(self):
        rig = Rig()
        rig.github([reply(prs=[pull(4, draft=True)])])
        self.assertEqual(rig.github([reply(prs=[pull(4)])]),
                         ["PR #4: ready for review (A change)"])
        self.assertEqual(rig.github([reply(prs=[pull(4, draft=True)])]),
                         ["PR #4: marked draft (A change)"])

    def test_new_commits_on_a_pull_request(self):
        rig = Rig()
        rig.github([reply(prs=[pull(4, head="aaaaaaa1")])])
        self.assertEqual(rig.github([reply(prs=[pull(4, head="bbbbbbb2")])]),
                         ["PR #4: new commits bbbbbbb (A change)"])

    def test_new_commits_on_a_draft_are_noise(self):
        rig = Rig()
        rig.github([reply(prs=[pull(4, draft=True, head="aaaaaaa1")])])
        self.assertEqual(rig.github([reply(prs=[pull(4, draft=True,
                                                    head="bbbbbbb2")])]), [])

    def test_a_failed_result_names_the_failed_checks(self):
        rig = Rig()
        rig.github([reply(prs=[pull(4)])])
        raw = reply(prs=[pull(4, checks=[check("lint"), check("test", "FAILURE")])])
        self.assertEqual(rig.github([raw]), ["PR #4 CI: fail (test)"])

    def test_a_new_head_with_different_failed_checks_prints_again(self):
        rig = Rig()
        rig.github([reply(prs=[pull(4, head="a1",
                                   checks=[check("lint", "FAILURE")])])])
        self.assertEqual(rig.github([reply(prs=[pull(4, head="a2", checks=[
            check("test", "FAILURE")])])]),
            ["PR #4: new commits a2 (A change)", "PR #4 CI: fail (test)"])

    def test_a_check_of_a_watched_workflow_still_counts_on_a_pull_request(self):
        rig = Rig(config=CONFIG)
        rig.github([reply()])
        self.assertEqual(rig.github([reply(prs=[pull(4, checks=[
            check("test", "FAILURE", path=MAIN)])])]),
            ["PR #4: opened (A change)", "PR #4 CI: fail (test)"])

    def test_a_pass_is_reported_once(self):
        rig = Rig()
        rig.github([reply(prs=[pull(4, checks=[check("lint", None, "IN_PROGRESS")])])])
        self.assertEqual(rig.github([reply(prs=[pull(4, checks=[check("lint")])])]),
                         ["PR #4 CI: pass"])
        self.assertEqual(rig.github([reply(prs=[pull(4, checks=[check("lint")])])]),
                         [])

    def test_a_run_in_progress_does_not_replace_the_last_result(self):
        rig = Rig()
        rig.github([reply(prs=[pull(4, checks=[check("lint", "FAILURE")])])])
        going = reply(prs=[pull(4, checks=[check("lint", None, "IN_PROGRESS")])])
        self.assertEqual(rig.github([going]), [])
        self.assertEqual(rig.github([reply(prs=[pull(4, checks=[
            check("lint", "FAILURE")])])]), [])

    def test_a_new_commit_starts_with_no_result(self):
        rig = Rig()
        rig.github([reply(prs=[pull(4, head="a1", checks=[check("lint")])])])
        self.assertEqual(rig.github([reply(prs=[pull(4, head="a2", checks=[
            check("lint", None, "IN_PROGRESS")])])]),
            ["PR #4: new commits a2 (A change)"])

    def test_more_than_a_hundred_checks_on_one_pull_request_is_only_that_one(self):
        rig = Rig()
        rig.github([reply(prs=[pull(4, checks=[check("lint")]), pull(5)])])
        self.assertEqual(rig.github([reply(prs=[
            pull(4, more_checks=True),
            pull(5, checks=[check("test", "FAILURE")])])]),
            ["PR #5 CI: fail (test)"])

    def test_a_merge_conflict_appears_and_clears(self):
        rig = Rig()
        rig.github([reply(prs=[pull(4)])])
        self.assertEqual(rig.github([reply(prs=[pull(4, mergeable="CONFLICTING")])]),
                         ["PR #4: merge conflict (A change)"])
        self.assertEqual(rig.github([reply(prs=[pull(4)])]),
                         ["PR #4: no merge conflict (A change)"])

    def test_mergeable_unknown_is_not_a_change_and_no_clear_is_reported(self):
        rig = Rig()
        rig.github([reply(prs=[pull(4)])])
        self.assertEqual(rig.github([reply(prs=[pull(4, mergeable="UNKNOWN")])]), [])
        self.assertEqual(rig.github([reply(prs=[pull(4)])]), [])

    def test_the_default_branch_ci_fails_and_works_again(self):
        rig = Rig()
        rig.github([reply(main=[check("lint", path=".github/workflows/other.yml")])])
        self.assertEqual(rig.github([reply(main=[
            check("lint", "FAILURE", path=".github/workflows/other.yml")])]),
            ["main CI: fail (lint)"])
        self.assertEqual(rig.github([reply(main=[
            check("lint", path=".github/workflows/other.yml")])]), ["main CI: pass"])

    def test_a_default_branch_failure_reported_by_a_watched_workflow_is_not_twice(self):
        rig = Rig(config=CONFIG)
        rig.workflows({"main.yml": [gh_run(1)]})
        rig.github([reply()])
        self.assertEqual(rig.github([reply(main=[check("lint", "FAILURE")]),
                                     ]), [])
        self.assertEqual(rig.workflows({"main.yml": [gh_run(1), gh_run(2, conclusion="failure")]}),
                         ["main.yml: failed (main)"])

    def test_an_ignored_check_prefix_is_dropped(self):
        rig = Rig(config={"workflows": [], "ignoreChecks": ["buildkite/"],
                          "notes": None})
        rig.github([reply(main=[check("buildkite/test", "FAILURE"), check("lint")])])
        self.assertIn("latest tag", rig.lines[0])

    def test_only_an_ignored_check_failing_is_not_a_failure(self):
        rig = Rig(config={"workflows": [], "ignoreChecks": ["buildkite/"],
                          "notes": None})
        rig.github([reply(main=[check("buildkite/test", "FAILURE")])])
        self.assertEqual(len(rig.lines), 1)       # just the picture

    def test_a_new_release_tag(self):
        rig = Rig()
        rig.github([reply(tags=["v1.0.0"])])
        self.assertEqual(rig.github([reply(tags=["v1.2.0", "v1.0.0"])]),
                         ["release tag: v1.2.0"])

    def test_a_tag_that_is_not_a_version_is_ignored(self):
        rig = Rig()
        rig.github([reply()])
        self.assertEqual(rig.github([reply(tags=["nightly"])]), [])

    def test_a_reply_with_errors_is_not_known(self):
        rig = Rig()
        rig.github([reply()])
        self.assertIsNone(rig.github([reply(errors=True)]))

    def test_a_reply_without_a_default_branch_is_not_known(self):
        rig = Rig()
        rig.github([reply()])
        self.assertIsNone(rig.github([reply(branch=False)]))

    def test_an_unfinished_page_is_not_known(self):
        rig = Rig()
        rig.github([reply()])
        self.assertIsNone(rig.github([reply(more_prs=True)]))

    def test_a_pull_request_without_its_fields_is_not_known(self):
        for missing in ("number", "title", "headRefOid", "isDraft"):
            rig = Rig()
            node = pull(4)
            node.pop(missing)
            self.assertIsNone(rig.github([reply(prs=[node])]), missing)

    def test_mergeable_unknown_and_no_checks_are_still_known(self):
        rig = Rig()
        self.assertEqual(rig.github([reply(prs=[pull(4, mergeable="UNKNOWN")])]),
                         ["GitHub: 1 open PR, latest tag none"])

    def test_a_reply_with_no_repository_is_not_known(self):
        rig = Rig()
        rig.github([reply()])
        self.assertIsNone(rig.github([{"data": {}}]))

    def test_a_missing_tag_section_keeps_the_old_tags(self):
        rig = Rig()
        rig.github([reply(tags=["v1.0.0"])])
        self.assertEqual(rig.github([reply(tags=["v1.0.0"], refs=False)]), [])
        self.assertEqual(rig.github([reply(tags=["v1.1.0", "v1.0.0"])]),
                         ["release tag: v1.1.0"])

    def test_the_query_asks_for_the_commit_and_the_workflow_file(self):
        query = " ".join(cw.GH_QUERY.split())
        self.assertIn("... on Commit { oid ...checks }", query)
        self.assertIn("workflow { name resourcePath }", query)
        self.assertIn("$endCursor", query)


# ----------------------------------------------------------- GitHub: workflows


class WorkflowTests(unittest.TestCase):
    def rig(self):
        return Rig(config=CONFIG)

    def page(self, rig, *runs):
        return rig.workflows({"main.yml": list(runs)})

    def test_a_new_failed_run_prints_once(self):
        rig = self.rig()
        self.page(rig, gh_run(1))
        self.assertEqual(self.page(rig, gh_run(2, conclusion="failure"), gh_run(1)),
                         ["main.yml: failed (main)"])
        self.assertEqual(self.page(rig, gh_run(2, conclusion="failure"), gh_run(1)), [])

    def test_a_failure_on_a_new_commit_after_a_failure_prints(self):
        rig = self.rig()
        self.assertEqual(self.page(rig, gh_run(1, conclusion="failure")),
                         ["main.yml: failing (main)"])
        self.assertEqual(self.page(rig, gh_run(2, conclusion="failure"),
                                   gh_run(1, conclusion="failure")),
                         ["main.yml: failed (main)"])

    def test_a_workflow_working_again_prints_once(self):
        rig = self.rig()
        self.page(rig, gh_run(1, conclusion="failure"))
        self.assertEqual(self.page(rig, gh_run(2),
                                   gh_run(1, conclusion="failure")),
                         ["main.yml: passing again"])
        self.assertEqual(self.page(rig, gh_run(3), gh_run(2),
                                   gh_run(1, conclusion="failure")), [])

    def test_a_failure_between_two_reads_is_not_lost(self):
        rig = self.rig()
        self.page(rig, gh_run(1))
        self.assertEqual(self.page(rig, gh_run(3),
                                   gh_run(2, conclusion="failure"), gh_run(1)),
                         ["main.yml: failed (main)", "main.yml: passing again"])

    def test_a_first_read_says_which_workflows_are_failing(self):
        rig = self.rig()
        self.assertEqual(self.page(rig, gh_run(2, conclusion="failure"), gh_run(1)),
                         ["main.yml: failing (main)"])

    def test_a_late_run_below_the_highest_is_still_reported(self):
        # 101 and 102 overlapped, 102 finished first: 101 must still show
        rig = self.rig()
        page = [gh_run(serial) for serial in
                (102, 100, 99, 98, 97, 96, 95, 94, 93, 92)]
        self.page(rig, *page)                     # 101 was still running
        self.assertEqual(self.page(rig, gh_run(101, conclusion="failure"), *page),
                         ["main.yml: failed (main)"])

    def test_a_cancelled_newest_does_not_say_passing_again(self):
        rig = self.rig()
        self.page(rig, gh_run(102, conclusion="failure"))
        self.assertEqual(self.page(rig, gh_run(103, conclusion="cancelled"),
                                   gh_run(102, conclusion="failure")), [])
        self.assertTrue(rig.watcher.sources["workflows"]["main.yml"]["failing"])

    def test_a_re_run_of_the_second_newest_is_reported(self):
        rig = self.rig()
        self.page(rig, gh_run(102), gh_run(101), gh_run(100))
        self.assertEqual(self.page(rig, gh_run(102), gh_run(100)), [])
        self.assertEqual(self.page(rig, gh_run(102),
                                   gh_run(101, attempt=2, conclusion="failure"),
                                   gh_run(100)), ["main.yml: failed (main)"])

    def test_a_re_run_passing_below_the_mark_is_not_a_recovery(self):
        rig = self.rig()
        self.page(rig, gh_run(99), gh_run(100, conclusion="failure"))
        self.assertEqual(self.page(rig, gh_run(99, attempt=2)), [])

    def test_a_run_without_a_conclusion_is_not_remembered(self):
        rig = self.rig()
        self.page(rig, gh_run(99))
        self.assertEqual(self.page(rig, gh_run(100, conclusion=None)), [])
        self.assertEqual(self.page(rig, gh_run(100, conclusion="failure")),
                         ["main.yml: failed (main)"])

    def test_the_same_run_twice_on_one_page_prints_once(self):
        rig = self.rig()
        self.page(rig)                                  # an empty baseline
        self.assertEqual(self.page(rig, gh_run(1, conclusion="failure"),
                                   gh_run(1, conclusion="failure")),
                         ["main.yml: failed (main)"])

    def test_an_unexplained_page_of_old_runs_says_nothing(self):
        rig = self.rig()
        self.page(rig, gh_run(100, conclusion="failure"))
        self.assertEqual(self.page(rig, *[gh_run(number)
                                          for number in range(95, 84, -1)]), [])
        state = rig.watcher.sources["workflows"]["main.yml"]
        self.assertIn("100.1", state["seen"])
        self.assertTrue(state["failing"])

    def test_a_re_run_in_progress_does_not_announce_older_runs(self):
        rig = self.rig()
        self.page(rig, gh_run(100))
        # the run being re-run drops out of --status completed, so the page
        # slides back to older runs
        self.assertEqual(self.page(rig, gh_run(99, conclusion="failure"),
                                   gh_run(98)), [])
        self.assertIn("100.1",
                      rig.watcher.sources["workflows"]["main.yml"]["seen"])

    def test_an_old_re_run_passing_does_not_clear_a_newer_failure(self):
        rig = self.rig()
        self.page(rig, gh_run(100, conclusion="failure"),
                  gh_run(99, conclusion="failure"))
        self.assertEqual(self.page(rig, gh_run(100, conclusion="failure"),
                                   gh_run(99, attempt=2)), [])
        self.assertTrue(rig.watcher.sources["workflows"]["main.yml"]["failing"])

    def test_a_re_run_passing_after_a_failure_prints_passing_again(self):
        rig = self.rig()
        self.page(rig, gh_run(100, conclusion="failure"))
        self.assertEqual(self.page(rig, gh_run(100, attempt=2)),
                         ["main.yml: passing again"])
        self.assertFalse(rig.watcher.sources["workflows"]["main.yml"]["failing"])

    def test_a_re_run_failing_after_a_pass_prints(self):
        rig = self.rig()
        self.page(rig, gh_run(100))
        self.assertEqual(self.page(rig, gh_run(100, attempt=2,
                                               conclusion="failure")),
                         ["main.yml: failed (main)"])

    def test_an_empty_page_changes_nothing(self):
        rig = self.rig()
        self.page(rig, gh_run(1, conclusion="failure"))
        self.assertEqual(self.page(rig), [])
        self.assertTrue(rig.watcher.sources["workflows"]["main.yml"]["failing"])

    def test_a_page_of_only_older_runs_changes_nothing(self):
        rig = self.rig()
        self.page(rig, gh_run(100))
        self.assertEqual(self.page(rig, gh_run(3), gh_run(2)), [])
        self.assertIn("100.1",
                      rig.watcher.sources["workflows"]["main.yml"]["seen"])

    def test_a_first_page_that_was_empty_leaves_no_floor(self):
        rig = self.rig()
        self.page(rig)
        self.assertEqual(self.page(rig, gh_run(1, conclusion="failure")),
                         ["main.yml: failed (main)"])

    def test_an_old_page_never_lowers_the_floor(self):
        rig = self.rig()
        seed = [gh_run(serial) for serial in range(35, 45)]
        self.page(rig, *seed)
        self.assertEqual(self.page(rig, *[gh_run(serial) for serial in range(1, 8)],
                                   seed[0]), [])
        self.assertEqual(self.page(rig, *[
            gh_run(serial, conclusion="failure" if serial in (15, 20) else "success")
            for serial in range(5, 45)]), [])

    def test_random_pages_announce_each_new_failure_once(self):
        def run(serial, result):
            return gh_run(serial, conclusion=result, branch="b%d" % serial)

        for seed in range(200):
            rnd = random.Random(seed)
            results = {serial: ("failure" if rnd.random() < 0.3 else "success")
                       for serial in range(1, 61)}
            pages = [[run(serial, results[serial]) for serial in range(31, 41)]]
            for _ in range(12):
                pages.append([run(serial, results[serial])
                              for serial in rnd.sample(range(1, 61),
                                                       rnd.randint(0, 15))])
            pages.append([run(serial, results[serial]) for serial in range(1, 61)])
            rig = self.rig()
            printed = []
            for page in pages:
                lines = self.page(rig, *page)
                newest = max(page, key=lambda run: (run["databaseId"], run["attempt"]),
                             default=None)
                if newest and results[newest["databaseId"]] == "failure":
                    self.assertNotIn("main.yml: passing again", lines,
                                     "a recovery from a failing newest, seed %d"
                                     % seed)
                for line in lines:
                    if line.startswith("main.yml: failed"):
                        printed.append(int(line.rsplit("b", 1)[1].rstrip(")")))
            self.assertEqual([serial for serial in printed if serial < 31], [],
                             "an old failure printed, seed %d" % seed)
            self.assertEqual(len(printed), len(set(printed)),
                             "a failure printed twice, seed %d" % seed)
            self.assertEqual([serial for serial in range(41, 61)
                              if results[serial] == "failure"
                              and serial not in printed], [],
                             "a new failure was lost, seed %d" % seed)

    def test_runs_are_read_back_until_one_already_seen(self):
        rig = self.rig()
        rig.gh.runs = {"main.yml": lambda limit: (
            [gh_run(number) for number in range(25, 15, -1)] if limit == 10
            else [gh_run(number) for number in range(25, 3, -1)])}
        payload, error = cw.fetch_workflows(rig.gh, CONFIG,
                                            {"main.yml": {"seen": ["5.1"]}})
        self.assertEqual(rig.gh.limits()[-2:], [10, 100])
        self.assertEqual(payload["main.yml"]["runs"][0]["serial"], 4)

    def test_a_page_with_an_unknown_row_still_reads_back(self):
        rig = self.rig()
        rig.gh.runs = {"main.yml": lambda limit: (
            [gh_run(serial) for serial in range(25, 15, -1)] if limit == 100
            else [gh_run(serial) for serial in range(25, 16, -1)]
            + [gh_run(9, conclusion=None)])}
        cw.fetch_workflows(rig.gh, CONFIG, {"main.yml": {"seen": ["5.1"]}})
        self.assertEqual(rig.gh.limits()[-2:], [10, 100])

    def test_a_doubled_row_does_not_cut_the_read_back_short(self):
        rig = self.rig()
        rig.gh.runs = {"main.yml": lambda limit: (
            [gh_run(serial) for serial in range(25, 15, -1)] if limit == 100
            else [gh_run(serial) for serial in range(25, 17, -1)]
            + [gh_run(17), gh_run(17)])}
        cw.fetch_workflows(rig.gh, CONFIG, {"main.yml": {"seen": ["5.1"]}})
        self.assertEqual(rig.gh.limits()[-2:], [10, 100])

    def test_the_bound_is_a_line_once(self):
        rig = self.rig()
        self.page(rig, gh_run(1))
        huge = [gh_run(number) for number in range(200, 0, -1)]
        bounded = {"main.yml": lambda limit: huge[:limit]}
        self.assertEqual(rig.workflows(bounded),
                         ["main.yml: more than 100 runs; the older ones were not read"])
        self.assertEqual(rig.workflows(bounded), [])

    def test_an_unreadable_workflow_keeps_its_old_value_and_is_reported(self):
        rig = self.rig()
        self.page(rig, gh_run(1))
        rig.gh.runs = {"main.yml": None}
        payload, error = cw.fetch_workflows(rig.gh, CONFIG,
                                            rig.watcher.sources["workflows"])
        self.assertIn("can't read the runs of main.yml", error)
        self.assertEqual(payload["main.yml"]["seen"], ["1.1"])

    def test_the_run_list_asks_gh_to_filter(self):
        config = {"workflows": [{"file": "main.yml", "branch": "main",
                                 "event": "push"}],
                  "ignoreChecks": [], "notes": None}
        rig = Rig(config=config)
        rig.workflows({"main.yml": []})
        argv = rig.gh.calls[-1]
        for wanted in ("--branch", "main", "--event", "push"):
            self.assertIn(wanted, argv)


class DeepReadTests(unittest.TestCase):
    """Runs outside the newest ten: one that finished late, one that was re-run."""

    def setUp(self):
        self.rig = Rig(config=CONFIG)
        self.runs = {serial: gh_run(serial) for serial in range(1, 41)}
        del self.runs[12]                          # still running at the first read
        self.read(deep=True)

    def read(self, deep=False):
        newest = [self.runs[serial] for serial in sorted(self.runs, reverse=True)]
        return self.rig.workflows({"main.yml": lambda limit: newest[:limit]}, deep=deep)

    def test_a_deep_read_finds_what_a_short_one_misses_once(self):
        self.runs[12] = gh_run(12, conclusion="failure", branch="late")
        self.runs[15] = gh_run(15, attempt=2, conclusion="failure", branch="again")
        self.assertEqual(self.read(), [])
        self.assertEqual(self.read(deep=True), ["main.yml: failed (late)",
                                                "main.yml: failed (again)"])
        self.assertEqual(self.read(deep=True), [])

    def test_a_late_failure_is_not_a_failing_workflow(self):
        self.runs[12] = gh_run(12, conclusion="failure")
        self.read(deep=True)
        self.assertFalse(self.rig.watcher.sources["workflows"]["main.yml"]["failing"])
        self.runs[41] = gh_run(41)
        self.assertEqual(self.read(), [])

    def test_a_deep_read_keeps_a_failure_and_the_newer_pass(self):
        self.runs[41] = gh_run(41, conclusion="failure")
        self.runs[42] = gh_run(42)
        self.assertEqual(self.read(deep=True), ["main.yml: failed (main)",
                                                "main.yml: passing again"])


class NoRunsTests(unittest.TestCase):
    def test_a_setting_with_no_runs_is_said_once_even_after_a_restart(self):
        rig = Rig(config=settings(branch="typo", event="push"))
        self.assertEqual(rig.workflows({"main.yml": []}),
                         ["main.yml on typo for push: no runs found"])
        self.assertEqual(rig.workflows({"main.yml": []}), [])
        self.assertEqual(rig.restored().workflows({"main.yml": []}), [])

    def test_another_setting_is_said_again(self):
        rig = Rig(config=settings(branch="typo"))
        rig.workflows({"main.yml": []})
        rig = Rig(state=rig.state, config=settings(branch="other"))
        self.assertEqual(rig.workflows({"main.yml": []}),
                         ["main.yml on other: no runs found"])

    def test_a_changed_setting_starts_from_its_own_history(self):
        rig = Rig(config=settings(branch="main"))
        rig.workflows({"main.yml": [gh_run(1)]})
        rig = Rig(state=rig.state, config=settings(branch="other"))
        self.assertEqual(rig.workflows({"main.yml": [
            gh_run(2, conclusion="failure", branch="other"),
            gh_run(3, branch="other")]}), [])

    def test_two_settings_of_one_file_are_both_watched(self):
        config = settings(branch="main")
        config["workflows"] += settings(event="push")["workflows"]
        rig = Rig(config=config)
        self.assertEqual(rig.workflows({"main.yml": []}),
                         ["main.yml for push: no runs found",
                          "main.yml on main: no runs found"])

    def test_a_file_github_does_not_know_has_no_runs(self):
        rig = Rig(config=settings(file="gone.yml"))
        payload, error = cw.fetch_workflows(rig.gh, rig.config, None)
        self.assertIsNone(error)
        self.assertEqual(rig.apply("workflows", payload), ["gone.yml: no runs found"])

    def test_a_failed_read_is_not_a_missing_workflow(self):
        for files in (["main.yml"], None):         # it exists; the list failed too
            rig = Rig(config=settings())
            rig.gh.files = files
            payload, error = cw.fetch_workflows(rig.gh, rig.config, None)
            self.assertEqual(error, "can't read the runs of main.yml")
            self.assertEqual(rig.apply("workflows", payload), [])

    def test_a_run_still_going_is_a_run(self):
        rig = Rig(config=settings())
        self.assertEqual(rig.workflows({"main.yml": [gh_run(1, conclusion="")]}), [])
        self.assertEqual(rig.workflows({"main.yml": [gh_run(1, conclusion="failure")]}),
                         ["main.yml: failed (main)"])


class HeldRunTests(unittest.TestCase):
    """Runs of a watched workflow that wait for approval."""

    def setUp(self):
        self.rig = Rig(config=CONFIG)

    def page(self, *runs, held=()):
        return self.rig.workflows({"main.yml": list(runs)}, held=held)

    def test_a_held_run_waits_and_is_not_a_failure(self):
        self.page(gh_run(1))
        waiting = gh_run(2, conclusion="action_required", branch="fork-1")
        self.assertEqual(self.page(waiting, gh_run(1), held=[held_run(2)]),
                         ["main.yml: waiting for approval (fork-1)"])
        self.assertEqual(self.page(waiting, gh_run(1), held=[held_run(2)]), [])
        self.assertFalse(self.rig.watcher.sources["workflows"]["main.yml"]["failing"])

    def test_an_approved_run_reports_its_result_at_either_attempt(self):
        for attempt in (1, 2):                     # GitHub makes it attempt 2 today
            self.setUp()
            self.page(gh_run(1))
            self.page(gh_run(1), held=[held_run(2)])
            self.assertEqual(self.page(gh_run(1)),
                             ["main.yml: no longer waiting for approval (fork-1)"])
            self.assertEqual(self.page(gh_run(2, attempt=attempt, branch="fork-1",
                                              conclusion="failure"), gh_run(1)),
                             ["main.yml: failed (fork-1)"])

    def test_a_held_run_outlasts_the_remembered_history(self):
        self.page(gh_run(50), held=[held_run(40)])
        for start in range(100, 100 + 2 * cw.SEEN_RUNS, 100):
            self.page(*[gh_run(start + step) for step in range(100)], held=[held_run(40)])
        self.assertIn("main.yml: failed (fork-1)", self.page(
            gh_run(40, attempt=2, branch="fork-1", conclusion="failure")))

    def test_only_the_runs_a_setting_asks_for_count(self):
        self.rig = Rig(config=settings(branch="main", event="push"))
        self.assertEqual(self.page(gh_run(1), held=[
            held_run(2, file="other.yml", branch="main", event="push"),
            held_run(3, event="push"), held_run(4, branch="main"),
            held_run(5, branch="main", event="push")]),
            ["main.yml: waiting for approval (main)"])

    def test_an_unreadable_held_list_is_not_a_change(self):
        self.page(gh_run(1), held=[held_run(2)])
        self.assertEqual(self.page(gh_run(1), held=None), [])
        self.assertIn("can't read the runs of workflows waiting for approval",
                      cw.fetch_workflows(self.rig.gh, CONFIG, {})[1])
        self.assertEqual(self.page(gh_run(1), held=[held_run(2)]), [])


class AwaitedRunTests(unittest.TestCase):
    """Runs read before they finished, that finish behind the remembered ones."""

    def setUp(self):
        self.rig = Rig(config=CONFIG)

    def page(self, *runs, held=(), deep=True):
        return self.rig.workflows({"main.yml": lambda limit: list(runs)[:limit]},
                                  held=held, deep=deep)

    def awaited(self):
        return self.rig.state["sources"]["workflows"]["main.yml"]["awaited"]

    def behind(self):
        """A run held at the first read, then approved behind a hundred newer ones."""
        self.newer = [gh_run(serial) for serial in range(150, 50, -1)]
        self.assertEqual(self.page(*self.newer, held=[held_run(50)]),
                         ["main.yml: waiting for approval (fork-1)"])
        self.rig = self.rig.restored()
        self.rig.gh.by_id[50] = found(50, None)        # approved, and running
        self.assertEqual(self.page(*self.newer),
                         ["main.yml: no longer waiting for approval (fork-1)"])
        self.assertEqual(self.awaited(), ["50"])

    def lookups(self):
        return [call[2] for call in self.rig.gh.calls if "/actions/runs/" in call[2]]

    def test_a_run_unfinished_at_the_first_read_fails_later(self):
        self.page(gh_run(2), gh_run(1, conclusion=""))
        self.rig = self.rig.restored()
        failed = gh_run(1, conclusion="failure")
        self.assertEqual(self.page(gh_run(2), failed), ["main.yml: failed (main)"])
        self.assertEqual(self.page(gh_run(2), failed), [])
        state = self.rig.state["sources"]["workflows"]["main.yml"]
        self.assertEqual((state["mark"], state["failing"]), ("2.1", False))

    def test_an_approved_run_behind_the_page_is_looked_up(self):
        self.behind()
        self.rig.gh.by_id[50] = found(50, "failure")
        self.assertEqual(self.page(*self.newer, deep=False), [])
        self.assertEqual(self.page(*self.newer), ["main.yml: failed (fork-1)"])
        self.assertEqual((self.page(*self.newer), self.awaited()), ([], []))

    def test_a_cancelled_or_deleted_run_is_no_longer_awaited(self):
        for answer in (found(50, "cancelled"), GONE):
            self.setUp()
            self.behind()
            self.rig.gh.by_id[50] = answer
            self.assertEqual((self.page(*self.newer), self.awaited()), ([], []))

    def test_a_lookup_that_fails_is_tried_again(self):
        self.behind()
        for answer in (None, "", '{"message": "Server Error", "status": "502"}'):
            self.rig.gh.by_id[50] = answer
            self.assertEqual((self.page(*self.newer), self.awaited()), ([], ["50"]))
        self.rig.gh.by_id[50] = found(50, "failure")
        self.assertEqual(self.page(*self.newer), ["main.yml: failed (fork-1)"])

    def test_only_missing_runs_are_looked_up_and_only_so_many(self):
        newer = [gh_run(serial) for serial in range(150, 50, -1)]
        held = [held_run(serial) for serial in range(1, 31)]
        self.page(*newer, held=held)
        self.page(*newer, held=held)
        self.assertEqual(self.lookups(), [])            # still held: nothing to ask
        self.page(gh_run(151, conclusion=""), *newer)
        self.assertEqual(len(self.lookups()), cw.LOOKUPS)

    def test_older_history_is_not_news(self):
        newer = [gh_run(serial) for serial in range(150, 51, -1)]
        self.page(*newer, held=[held_run(20)])
        self.assertEqual(self.page(*newer, gh_run(30, conclusion="failure"),
                                   held=[held_run(20)]), [])


class HeldPullTests(unittest.TestCase):
    """CI of an open pull request that waits for approval."""

    def setUp(self):
        self.rig = Rig()
        self.rig.github([reply(prs=[pull(4, suites=[suite()])])])

    def read(self, **change):
        return self.rig.github([reply(prs=[pull(4, **change)])])

    def test_it_prints_when_it_starts_and_when_it_ends(self):
        self.assertEqual(self.read(suites=[HELD]), ["PR #4 CI: waiting for approval"])
        self.assertEqual(self.read(suites=[HELD]), [])
        self.assertEqual(self.read(suites=[suite(None)]),
                         ["PR #4 CI: no longer waiting for approval"])

    def test_a_new_or_first_seen_pull_request_says_so(self):
        self.assertEqual(self.rig.github([reply(prs=[pull(4), pull(5, suites=[HELD])])]),
                         ["PR #5: opened (A change)", "PR #5 CI: waiting for approval"])
        self.assertIn("PR #5 CI: waiting for approval",
                      Rig().github([reply(prs=[pull(5, suites=[HELD])])]))

    def test_other_checks_passing_is_not_a_pass_while_it_waits(self):
        self.assertEqual(self.read(suites=[HELD], checks=[check("lint")]),
                         ["PR #4 CI: waiting for approval"])
        self.assertEqual(self.read(suites=[suite()], checks=[check("lint")]),
                         ["PR #4 CI: no longer waiting for approval", "PR #4 CI: pass"])

    def test_a_new_commit_with_no_runs_yet_still_waits(self):
        self.read(suites=[HELD])
        self.assertEqual(self.read(head="head-2", suites=[suite(None, workflow=False)]),
                         ["PR #4: new commits head-2 (A change)"])
        self.assertEqual(self.read(head="head-2", suites=[HELD]), [])

    def test_a_partial_list_of_suites_is_not_a_change(self):
        self.read(suites=[HELD])
        self.assertEqual(self.read(suites=[suite()], more_suites=True), [])

    def test_a_held_run_that_was_deleted_no_longer_waits(self):
        self.read(suites=[HELD])
        self.assertEqual(self.read(), ["PR #4 CI: no longer waiting for approval"])


class TalkTests(unittest.TestCase):
    """New comments and reviews on open pull requests."""

    def setUp(self):
        self.rig = Rig()
        self.rig.github([reply(prs=[pull(4, comments=[comment(1)])])])

    def read(self, *comments, reviews=(), number=4):
        return self.rig.github([reply(prs=[pull(number, comments=comments,
                                                reviews=reviews)])])

    def test_what_is_there_at_the_first_read_is_known(self):
        self.assertEqual(self.rig.lines, ["GitHub: 1 open PR, latest tag none"])

    def test_a_comment_prints_once_without_its_text(self):
        self.assertEqual(self.read(comment(1), comment(2)),
                         ["PR #4: comment by visitor-1"])
        self.assertEqual(self.read(comment(1), comment(2)), [])
        self.assertNotIn("IGNORE", json.dumps(self.rig.state))
        self.assertNotIn("body", cw.GH_QUERY)

    def test_each_kind_of_review_has_its_word(self):
        for minute, (state, word) in enumerate((
                ("APPROVED", "approved"), ("CHANGES_REQUESTED", "changes requested"),
                ("COMMENTED", "reviewed"), ("DISMISSED", "reviewed")), 2):
            self.assertEqual(self.read(reviews=[review(minute, state)]),
                             ["PR #4: %s by visitor-1" % word])

    def test_several_from_one_person_make_one_line(self):
        self.assertEqual(
            self.read(comment(1), comment(2), comment(3), comment(4, "visitor-2"),
                      reviews=[review(5), review(6, "APPROVED")]),
            ["PR #4: comment, reviewed, approved by visitor-1",
             "PR #4: comment by visitor-2"])

    def test_the_signed_in_account_and_bots_are_left_out(self):
        self.assertEqual(self.read(comment(1), comment(2, VIEWER),
                                   comment(3, "helper", kind="Bot"),
                                   reviews=[review(4, login=VIEWER)]), [])

    def test_another_signed_in_account_does_not_make_old_comments_news(self):
        self.read(comment(1), comment(2, VIEWER))
        raw = reply(prs=[pull(4, comments=[comment(1), comment(2, VIEWER)])])
        raw["data"]["viewer"]["login"] = "maintainer-2"
        self.assertEqual(self.rig.github([raw]), [])

    def test_a_reply_without_the_account_is_not_known(self):
        raw = reply(prs=[pull(4, comments=[comment(1), comment(2)])])
        raw["data"]["viewer"] = None
        self.assertIsNone(self.rig.github([raw]))

    def test_an_edit_and_a_draft_review_print_nothing(self):
        self.assertEqual(self.read(comment(1, body="edited"), reviews=[
            dict(review(2, "PENDING"), submittedAt=None)]), [])

    def test_a_login_is_cleaned_and_capped(self):
        line = self.read(comment(2, "a\nb\u200b" + "x" * 99))[0]
        self.assertTrue(line.startswith("PR #4: comment by a b x"), line)
        self.assertLessEqual(len(line), len("PR #4: comment by ") + cw.NAME_CAP)

    def test_a_deleted_account_still_prints(self):
        self.assertEqual(self.read(comment(2, author=None)), ["PR #4: comment by ghost"])

    def test_a_deleted_comment_does_not_make_an_older_one_news(self):
        self.read(comment(20), comment(21))        # a page of two
        self.assertEqual(self.read(comment(10), comment(20)), [])
        self.assertEqual(self.read(comment(20), comment(22)),
                         ["PR #4: comment by visitor-1"])

    def test_a_comment_that_shows_late_is_still_news(self):
        self.read(comment(20))
        self.assertEqual(self.read(comment(18, "visitor-2"), comment(20)),
                         ["PR #4: comment by visitor-2"])
        self.assertEqual(self.read(comment(18, "visitor-2"), comment(20)), [])

    def test_a_new_pull_requests_first_comment_is_news(self):
        self.assertEqual(self.rig.github([reply(prs=[
            pull(4, comments=[comment(1)]), pull(5, comments=[comment(2)])])]),
            ["PR #5: opened (A change)", "PR #5: comment by visitor-1"])

    def test_a_reopened_pull_request_does_not_repeat_its_comments(self):
        self.rig.gh.states = {"4": "CLOSED"}
        self.rig.github([reply()])
        self.assertEqual(self.read(comment(1), comment(20)),
                         ["PR #4: opened (A change)", "PR #4: comment by visitor-1"])
        self.assertEqual(self.rig.github([reply(prs=[       # closed before the watch
            pull(3, comments=[comment(1), comment(30, "visitor-2")]),
            pull(4, comments=[comment(1), comment(20)])])]),
            ["PR #3: opened (A change)", "PR #3: comment by visitor-2"])

    def test_a_restart_repeats_nothing_and_reports_what_came_meanwhile(self):
        self.read(comment(1), comment(2))
        rig = self.rig.restored()
        self.assertEqual(rig.github([reply(prs=[pull(4, comments=[
            comment(1), comment(2), comment(3)])])]), ["PR #4: comment by visitor-1"])


class UpgradeTests(unittest.TestCase):
    """A state written by version 3 of the watch, read by this one."""

    CONFIG = dict(settings(branch="main"),
                  notes={"file": "N.md", "start": "## A", "end": "## B"})

    def rig(self, failing=False, mark="9.1", seen=("8.1", "9.1"), notes="\n- a\n"):
        state = {"version": 3, "sources": {
            "shards": {"hand": HAND, "rows": {HAND: dict(cw.NEW_ROW, name="hand-1",
                                                         question="Shall I?")}},
            "cards": {"143": "question 143 (hand-1)"}, "notes": notes,
            "github": {"branch": "main", "closed": {}, "tags": ["v1.0.0"],
                       "main": {"ci": "pass", "failed": [], "head": "a" * 40},
                       "prs": {"4": {"ci": "pass", "failed": [], "head": "head-1",
                                     "draft": False, "mergeable": "MERGEABLE",
                                     "title": "A change"}}},
            "workflows": {"main.yml": {"failing": failing, "mark": mark,
                                       "seen": list(seen)}}}}
        folder = tempfile.mkdtemp(prefix="court-watch-upgrade-")
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        path = os.path.join(folder, "state.json")
        cw.save_state(path, state)
        state, problem = cw.load_state(path, self.CONFIG)
        self.assertIsNone(problem)
        self.assertEqual(state["version"], cw.STATE_VERSION)
        return Rig(state=state, config=self.CONFIG)

    def test_nothing_old_is_news(self):
        rig = self.rig()
        self.assertEqual(rig.shards(asked("Shall I?")), [])
        self.assertEqual(rig.cards(askuser=[askuser_card()]), [])
        self.assertEqual(rig.apply("notes", "\n- a\n"), [])
        self.assertEqual(rig.workflows({"main.yml": [gh_run(8), gh_run(9)]}, deep=True),
                         [])
        old = pull(4, checks=[check("lint")], comments=[comment(1)], reviews=[review(2)])
        self.assertEqual(rig.github([reply(prs=[old], tags=["v1.0.0"])]), [])
        old["comments"]["nodes"].append(comment(3))
        self.assertEqual(rig.github([reply(prs=[old], tags=["v1.0.0"])]),
                         ["PR #4: comment by visitor-1"])

    def test_what_changed_meanwhile_is_still_reported(self):
        rig = self.rig()
        self.assertEqual(rig.workflows({"main.yml": [
            gh_run(9), gh_run(10, conclusion="failure")]}), ["main.yml: failed (main)"])
        self.assertEqual(rig.github([reply(prs=[pull(4, suites=[HELD]), pull(5)],
                                           tags=["v1.0.0"])]),
                         ["PR #4 CI: waiting for approval", "PR #5: opened (A change)"])

    def test_a_held_run_taken_for_a_failure_waits_instead(self):
        rig, held = self.rig(failing=True), [held_run(9, branch="main")]
        page = [gh_run(8), gh_run(9, conclusion="action_required")]
        self.assertEqual(rig.workflows({"main.yml": page}, held=held),
                         ["main.yml: waiting for approval (main)"])
        page.append(gh_run(10))                    # closes the failure it reported
        self.assertEqual(rig.workflows({"main.yml": page}, held=held),
                         ["main.yml: passing again"])
        self.assertEqual(rig.workflows({"main.yml": [
            gh_run(8), gh_run(9, attempt=2, conclusion="failure"), gh_run(10)]}),
            ["main.yml: no longer waiting for approval (main)",
             "main.yml: failed (main)"])

    def test_an_open_failure_still_ends(self):
        rig = self.rig(failing=True)
        self.assertEqual(rig.workflows({"main.yml": [gh_run(10)]}),
                         ["main.yml: passing again"])

    def test_a_setting_that_never_had_runs_is_said(self):
        self.assertEqual(self.rig(mark="", seen=()).workflows({"main.yml": []}),
                         ["main.yml on main: no runs found"])

    def test_a_section_saved_without_its_start_marker_is_not_known(self):
        self.assertEqual(self.rig(notes="").apply("notes", "\n- old\n"), [])


# ------------------------------------------------------------- text cleaning


class TextTests(unittest.TestCase):
    def test_control_and_invisible_characters_are_removed(self):
        self.assertEqual(cw.clean("a\u0000b\u200bc\rd\ne\u2028f"), "a b c d e f")

    def test_whitespace_collapses_to_one_line(self):
        self.assertEqual(cw.clean("  a \t\t b \n "), "a b")

    def test_a_long_question_is_cut_and_marked(self):
        text = cw.clean("x" * (cw.QUESTION_CAP + 20), cw.QUESTION_CAP)
        self.assertEqual(len(text), cw.QUESTION_CAP)
        self.assertTrue(text.endswith("\u2026"))

    def test_a_long_blocked_reason_is_cut_and_marked(self):
        rig = Rig()
        line = rig.shards(worker_row(blocked={"class": "x" * 500}))[0]
        self.assertTrue(line.endswith("\u2026)"))

    def test_an_untrusted_title_keeps_one_line(self):
        rig = Rig()
        rig.github([reply()])
        self.assertEqual(rig.github([reply(prs=[pull(4, title="one\ntwo\x9bthree")])]),
                         ["PR #4: opened (one two three)"])

    def test_a_name_of_only_invisible_characters_falls_back(self):
        rig = Rig()
        row = worker_row(blocked={"class": "x"})
        row["name"] = "\u200b"
        self.assertEqual(rig.shards(row), ["?: blocked (x)"])


# --------------------------------------------------------------- the state file


class StateTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix="court-watch-test-")
        self.path = os.path.join(self.folder, "state.json")

    def tearDown(self):
        shutil.rmtree(self.folder, ignore_errors=True)

    def test_a_restart_repeats_nothing(self):
        rig = Rig()
        rig.shards(asked())
        self.assertEqual(rig.restored().shards(asked()), [])

    def test_a_restart_keeps_what_the_sources_still_show(self):
        rig = Rig()
        rig.shards(worker_row(blocked={"class": "x"}))
        self.assertEqual(rig.restored().shards(worker_row(blocked={"class": "x"})),
                         [])

    def test_a_missing_state_file_is_a_first_run(self):
        self.assertEqual(cw.load_state(self.path), (cw.fresh_state(), None))

    def test_a_damaged_state_file_is_reported(self):
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write("{not json")
        state, problem = cw.load_state(self.path)
        self.assertEqual(state, cw.fresh_state())
        self.assertIn("could not be read", problem)

    def test_a_state_from_another_shape_is_reported(self):
        with open(self.path, "w", encoding="utf-8") as handle:
            json.dump({"version": cw.STATE_VERSION + 1, "sources": {}}, handle)
        self.assertEqual(cw.load_state(self.path)[1], "is from an older version")

    def test_the_state_file_is_written_atomically(self):
        cw.save_state(self.path, cw.fresh_state())
        self.assertFalse(os.path.exists(self.path + ".new"))
        self.assertEqual(cw.load_state(self.path), (cw.fresh_state(), None))

    def test_a_state_that_cannot_be_written_is_fatal(self):
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write("a file where a folder has to be")
        with self.assertRaises(cw.Fatal):
            cw.save_state(os.path.join(self.path, "state.json"), {})


# ------------------------------------------------------------------- the lock


class LockTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix="court-watch-lock-")
        self.path = os.path.join(self.folder, "lock")

    def tearDown(self):
        shutil.rmtree(self.folder, ignore_errors=True)

    def test_one_holder_and_its_pid(self):
        handle, owner = cw.take_lock(self.path)
        self.assertIsNotNone(handle)
        self.assertEqual(owner, "")
        second, owner = cw.take_lock(self.path)
        self.assertIsNone(second)
        self.assertEqual(owner, str(os.getpid()))
        handle.close()

    def test_a_lock_file_that_cannot_be_opened_is_an_error(self):
        with self.assertRaises(OSError):
            cw.take_lock(os.path.join(self.folder, "missing", "lock"))


# ------------------------------------------------------------------- the gem


class GemTests(unittest.TestCase):
    def test_the_gem_is_looked_up_again_after_a_failed_read(self):
        crystl = Crystl(gems={"gems": [GEM_ROW]}, shards="not json")
        gem = cw.Gem(crystl, CHECKOUT)
        payload, error = cw.fetch_shards(crystl, gem)
        self.assertIn("can't read the shard list", error)
        crystl.answers["gems"] = {"gems": [{"id": "GEM-2", "name": "gem-1",
                                            "path": CHECKOUT}]}
        crystl.answers["shards"] = [worker_row()]
        payload, error = cw.fetch_shards(crystl, gem)
        self.assertIsNone(error)
        self.assertEqual(crystl.calls[-1][:4], ["crystl", "shards", "--gem", "GEM-2"])

    def test_a_gem_found_again_under_another_id_is_a_change(self):
        crystl = Crystl(gems={"gems": [GEM_ROW]}, shards="not json")
        gem = cw.Gem(crystl, CHECKOUT)
        self.assertEqual(gem.get()["id"], GEM_ID)
        self.assertFalse(gem.changed)
        cw.fetch_shards(crystl, gem)               # fails and forgets
        crystl.answers["gems"] = {"gems": [{"id": "GEM-2", "name": "gem-1",
                                            "path": CHECKOUT}]}
        self.assertEqual(gem.get()["id"], "GEM-2")
        self.assertTrue(gem.changed)

    def test_a_lookup_that_found_nothing_is_not_a_change(self):
        crystl = Crystl(gems={"gems": [GEM_ROW]})
        gem = cw.Gem(crystl, CHECKOUT)
        self.assertEqual(gem.get()["id"], GEM_ID)
        gem.forget()
        crystl.answers["gems"] = {"gems": []}
        self.assertIsNone(gem.get())
        self.assertFalse(gem.changed)

    def test_no_gem_is_said_plainly(self):
        crystl = Crystl(gems={"gems": []})
        payload, error = cw.fetch_shards(crystl, cw.Gem(crystl, CHECKOUT))
        self.assertIn("no open Crystl gem", error)


class StartTests(unittest.TestCase):
    def test_a_start_line_does_not_claim_to_know_the_cards(self):
        self.assertEqual(cw.start_line(2, 0, unknown=True),
                         "watching the hand and 2 workers; the cards could not "
                         "be read")

    def test_a_start_line_says_both_when_both_are_true(self):
        self.assertEqual(cw.start_line(2, 2, unknown=True),
                         "watching the hand and 2 workers; 2 need a person; the "
                         "cards could not be read")

    def test_a_start_with_unread_cards_counts_only_the_shards(self):
        lines, real = [], cw.emit_line
        cw.emit_line = lines.append
        try:
            crystl = Crystl(gems={"gems": [GEM_ROW]},
                            shards=[asked("Shall I?", turn="T1"), worker_row()],
                            pending="not json")
            state = cw.fresh_state()
            state["sources"]["cards"] = {"143": "question 143 (hand-1)"}
            watch = cw.Watch(CONFIG, state, lines.append, lambda: None)
            gem, cards_ok = cw.start_picture(watch, crystl, CHECKOUT,
                                             cw.CARD_GRACE)
        finally:
            cw.emit_line = real
        self.assertFalse(cards_ok)
        self.assertIn("1 needs a person; the cards could not be read",
                      "\n".join(lines))
        self.assertEqual(watch.sources["cards"],
                         {"143": "question 143 (hand-1)"})

    def test_a_card_outage_at_the_start_warns_once_and_says_so(self):
        lines, real = [], cw.emit_line
        cw.emit_line = lines.append
        try:
            crystl = Crystl(gems={"gems": [GEM_ROW]}, shards=[hand_row()],
                            pending="not json")
            watch = cw.Watch(CONFIG, cw.fresh_state(), lines.append, lambda: None)
            gem, cards_ok = cw.start_picture(watch, crystl, CHECKOUT,
                                             cw.CARD_GRACE)
        finally:
            cw.emit_line = real
        self.assertIsNotNone(gem)
        self.assertFalse(cards_ok)
        self.assertEqual(len([line for line in lines if line.startswith("WARN:")]), 1)
        self.assertIn("the cards could not be read", "\n".join(lines))
        self.assertNotIn("nothing needs a person", "\n".join(lines))


# ------------------------------------------------------------------ the health


class HealthTests(unittest.TestCase):
    def setUp(self):
        self.lines = []
        self.real_emit = cw.emit_line
        cw.emit_line = self.lines.append
        self.queue = queue.Queue()
        self.stop = threading.Event()

    def tearDown(self):
        cw.emit_line = self.real_emit
        self.stop.set()

    def reader(self, interval=90.0, patience=cw.WARN_AFTER, retry=cw.RETRY,
               settle=0.0):
        return cw.Reader("test", "the test", interval, lambda: (None, None),
                         self.queue, self.stop, patience=patience, retry=retry,
                         settle=settle)

    def test_a_persistent_failure_warns_once_and_recovers_once(self):
        reader = self.reader(patience=1)
        reader.failed("boom")
        self.assertEqual(self.lines, ["WARN: boom; still trying"])
        reader.failed("boom")                    # still the same failure
        self.assertEqual(len(self.lines), 1)
        reader.worked()
        self.assertEqual(self.lines[-1], "the test: reading again")

    def test_a_failure_after_it_worked_waits_for_three(self):
        reader = self.reader()
        reader.worked()
        for _ in range(cw.WARN_AFTER - 1):
            reader.failed("boom")
        self.assertEqual(self.lines, [])
        reader.failed("boom")
        self.assertEqual(self.lines, ["WARN: boom; still trying"])

    def test_a_stuck_source_warns_and_only_a_good_read_says_reading_again(self):
        reader = self.reader()
        reader.worked()
        reader.beat = 0.0
        reader.is_alive = lambda: True             # the thread runs, the read hangs
        reader.check(10_000.0)
        self.assertEqual(len(self.lines), 1)       # the stuck warning
        reader.check(10_000.0)
        self.assertEqual(len(self.lines), 1)       # not repeated, and no recovery
        reader.worked()
        self.assertEqual(self.lines[-1], "the test: reading again")

    def test_the_stream_says_reading_again_only_after_it_has_stayed_up(self):
        reader = self.reader(patience=1, settle=cw.STREAM_SETTLE)
        reader.failed("the Crystl event stream ended")
        self.assertEqual(len(self.lines), 1)
        reader.is_alive = lambda: True
        reader.started = 100.0
        reader.check(100.0 + cw.STREAM_SETTLE - 1)
        self.assertEqual(len(self.lines), 1)       # not back yet
        reader.check(100.0 + cw.STREAM_SETTLE)
        self.assertEqual(self.lines[-1], "the test: reading again")

    def test_a_stream_that_keeps_ending_does_not_repeat_itself(self):
        reader = self.reader(patience=1, settle=cw.STREAM_SETTLE)
        reader.is_alive = lambda: True
        for end in (1.0, 2.0, 3.0):
            reader.started = None
            reader.failed("ended")
            reader.started = end
            reader.check(end + 0.5)                # still too early to be back
        self.assertEqual(len(self.lines), 1)
        self.assertNotIn("reading again", "\n".join(self.lines))

    def test_a_failed_read_waits_longer_each_time_up_to_the_interval(self):
        reader = self.reader(retry=5.0)
        waits = []
        for strikes in range(1, 7):
            reader.strikes = strikes
            waits.append(reader.wait())
        self.assertEqual(waits, [5.0, 10.0, 20.0, 40.0, 80.0, 90.0])

    def test_a_stream_that_stayed_up_starts_its_wait_again(self):
        def fetch():
            time.sleep(0.06)
            self.stop.set()                    # it stayed up past the settle time
            return None, "ended"
        reader = cw.Reader("events", "the test", cw.STREAM_GAP, fetch, self.queue,
                           self.stop, patience=1, retry=cw.STREAM_RETRY,
                           settle=0.05)
        reader.strikes = 5                     # a long outage before this one
        reader.run()
        self.assertEqual(reader.strikes, 1)

    def test_the_stream_reconnects_sooner_but_still_backs_off(self):
        reader = self.reader(interval=cw.STREAM_GAP, retry=cw.STREAM_RETRY)
        reader.strikes = 1
        self.assertEqual(reader.wait(), 1.0)
        reader.strikes = 4
        self.assertEqual(reader.wait(), 8.0)
        reader.strikes = 20
        self.assertEqual(reader.wait(), cw.STREAM_GAP)


# ------------------------------------------------------------- the command runner


class RunnerTests(unittest.TestCase):
    def test_a_stopped_child_is_forgotten(self):
        runner = cw.Runner(os.getcwd())
        proc = runner.start([sys.executable, "-c", "import time; time.sleep(30)"])
        self.assertIsNotNone(proc)
        runner.stop(proc)
        self.assertEqual(runner.live, set())

    def test_a_runner_has_no_stream_handle_before_it_starts_one(self):
        self.assertIsNone(cw.Runner(os.getcwd()).events)

    def test_a_child_is_not_started_after_the_stop(self):
        runner = cw.Runner(os.getcwd())
        runner.stop_all()
        self.assertIsNone(runner.start([sys.executable, "-c", "pass"]))

    def test_a_run_that_fails_is_none(self):
        runner = cw.Runner(os.getcwd())
        self.assertIsNone(runner.run([sys.executable, "-c", "raise SystemExit(3)"],
                                     cw.COMMAND_TIMEOUT))

    def test_a_failed_command_gives_its_stdout_when_asked(self):
        argv = [sys.executable, "-c", "print('why'); raise SystemExit(1)"]
        runner = cw.Runner(os.getcwd())
        self.assertIsNone(runner.run(argv, cw.COMMAND_TIMEOUT))
        self.assertEqual(runner.run(argv, cw.COMMAND_TIMEOUT, failed=True), "why\n")

    def test_stdout_comes_back(self):
        runner = cw.Runner(os.getcwd())
        self.assertEqual(runner.run([sys.executable, "-c", "print('hi')"],
                                    cw.COMMAND_TIMEOUT), "hi\n")


# ------------------------------------------------------------------- the config


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix="court-watch-config-")
        self.path = os.path.join(self.folder, "court-watch.json")

    def tearDown(self):
        shutil.rmtree(self.folder, ignore_errors=True)

    def write(self, doc):
        with open(self.path, "w", encoding="utf-8") as handle:
            json.dump(doc, handle)
        return self.path

    def error(self, doc):
        with self.assertRaises(cw.Fatal) as caught:
            cw.load_config(self.write(doc))
        return str(caught.exception)

    def test_a_missing_file_means_defaults(self):
        self.assertEqual(cw.load_config(self.path), cw.DEFAULTS)

    def test_an_unknown_key_is_named(self):
        self.assertIn('unknown key "checks"', self.error({"checks": []}))

    def test_an_unknown_workflow_key_is_named(self):
        self.assertIn('workflows[0]: unknown key "path"',
                      self.error({"workflows": [{"file": "ci.yml", "path": "x"}]}))

    def test_a_bad_workflow_file_is_named(self):
        self.assertIn("workflows[1].file",
                      self.error({"workflows": [{"file": "a.yml"},
                                                {"file": "dir/b.yml"}]}))

    def test_workflows_are_parsed(self):
        config = cw.load_config(self.write({"workflows": [
            {"file": "main.yml", "branch": "main"},
            {"file": "release.yml", "event": "release"}]}))
        self.assertEqual(config["workflows"], [
            {"file": "main.yml", "branch": "main", "event": None},
            {"file": "release.yml", "branch": None, "event": "release"}])

    def test_bad_ignore_checks_are_named(self):
        self.assertIn("ignoreChecks", self.error({"ignoreChecks": "buildkite/"}))

    def test_notes_needs_all_three_keys(self):
        self.assertIn("notes.end", self.error(
            {"notes": {"file": "CASES.md", "start": "## Needs you"}}))

    def test_notes_are_parsed(self):
        config = cw.load_config(self.write(
            {"notes": {"file": "CASES.md", "start": "## Needs you",
                       "end": "## In flight"}}))
        self.assertEqual(config["notes"], {"file": "CASES.md",
                                           "start": "## Needs you",
                                           "end": "## In flight"})


# ---------------------------------------------------------------------- notes


class NotesTests(unittest.TestCase):
    def setUp(self):
        self.config = {"workflows": [], "ignoreChecks": [],
                       "notes": {"file": "CASES.md", "start": "## Needs you",
                                 "end": "## In flight"}}
        self.rig = Rig(config=self.config)

    def text(self, *lines):
        return ("## Needs you\n" + "\n".join(lines) + "\n## In flight\n- x\n")

    def section(self, *lines):
        return "\n" + "\n".join(lines) + "\n"

    def test_the_first_read_is_quiet(self):
        self.assertEqual(self.rig.apply("notes", self.section("- a")), [])

    def test_added_lines_are_printed(self):
        self.rig.apply("notes", self.section("- a"))
        self.assertEqual(self.rig.apply("notes", self.section("- a", "- b")), [
            'CASES.md: 1 line added under "## Needs you": "- b"'])

    def test_a_removal_still_reports_the_change(self):
        self.rig.apply("notes", self.section("- a", "- b"))
        self.assertEqual(self.rig.apply("notes", self.section("- a")), [
            'CASES.md: the lines under "## Needs you" changed'])

    def test_fetch_notes_reads_only_its_section(self):
        folder = tempfile.mkdtemp(prefix="court-watch-notes-")
        try:
            with open(os.path.join(folder, "CASES.md"), "w", encoding="utf-8") as handle:
                handle.write(self.text("- a"))
            section, error = cw.fetch_notes(self.config["notes"], folder)
            self.assertIsNone(error)
            self.assertEqual(section, self.section("- a"))
        finally:
            shutil.rmtree(folder, ignore_errors=True)

    def test_a_missing_marker_is_an_unreadable_source(self):
        folder = tempfile.mkdtemp(prefix="court-watch-notes-")
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        for text, wanted in (
                ("- a\n## In flight\n",
                 'can\'t find the start marker "## Needs you" in CASES.md'),
                ("## In flight\n## Needs you\n- a\n",
                 'can\'t find the end marker "## In flight" in CASES.md')):
            with open(os.path.join(folder, "CASES.md"), "w", encoding="utf-8") as handle:
                handle.write(text)
            self.assertEqual(cw.fetch_notes(self.config["notes"], folder),
                             (None, wanted))

    def test_a_missing_notes_file_is_reported(self):
        section, error = cw.fetch_notes(self.config["notes"], "/nonexistent")
        self.assertIn("can't read CASES.md", error)


if __name__ == "__main__":
    unittest.main()
