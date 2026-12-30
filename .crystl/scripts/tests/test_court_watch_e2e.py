"""End-to-end tests for the watch's start picture and its restarts.

The real script runs as a child process against stand-in `crystl` and `gh`
commands: no network, no Crystl, no GitHub.
"""
import json
import os
import signal
import unittest

from harness import CourtTest, GEM, HAND, hand, page, shard


class StartTests(CourtTest):
    def test_the_start_picture_and_a_question(self):
        court = self.court_at([hand(), shard(lastTurnShape="asked",
                                            lastTurnEndedAt="T1",
                                            lastTurnPreview="Shall I?")])
        watcher = court.start()
        watcher.until("worker-1: waiting for an answer (Shall I?)")
        watcher.until("watching the hand and 1 worker; 1 needs a person")
        watcher.until("GitHub: 0 open PRs, latest tag v0.1.0")
        self.assertEqual(watcher.stop(signal.SIGINT), 0)

    def test_a_failed_turn_shows_at_the_start(self):
        court = self.court_at([hand(), shard(lastTurnShape="errored",
                                            lastTurnEndedAt="T1",
                                            lastTurnPreview="the model failed")])
        watcher = court.start()
        watcher.until("worker-1: turn failed (the model failed)")
        watcher.until("watching the hand and 1 worker; 1 needs a person")
        watcher.stop()

    def test_a_failing_workflow_prints_on_its_own_line(self):
        court = self.court_at(config={"workflows": [{"file": "main.yml"}],
                                      "ignoreChecks": []})
        court.write("data/runs-main.yml.json", json.dumps([{
            "databaseId": 2, "attempt": 1, "conclusion": "failure",
            "headBranch": "main", "workflowName": "CI"}]))
        watcher = court.start()
        watcher.until("GitHub: 0 open PRs, latest tag v0.1.0")
        watcher.until("main.yml: failing (main)")
        watcher.stop()

    def test_a_card_outage_at_the_start_warns_once_and_recovers(self):
        court = self.court_at()
        court.write("data/askuser.json", "not json")
        watcher = court.start()
        watcher.until("WARN: can't read the approval and question cards")
        watcher.until("the cards could not be read")
        watcher.settle(1.0)
        self.assertEqual(len([line for line in watcher.lines
                              if line.startswith("WARN:")]), 1,
                         "the card outage was reported twice")
        court.write("data/askuser.json", '{"askuser": []}')
        watcher.until("Crystl cards: reading again", timeout=20)
        watcher.stop()

    def test_a_restart_repeats_nothing_and_loses_nothing(self):
        court = self.court_at([hand(), shard()])
        first = court.start()
        first.until("watching the hand")
        first.settle(0.5)
        self.assertNotIn("waiting for an answer", "\n".join(first.lines))
        first.stop()

        court.shards([hand(), shard(lastTurnShape="asked", lastTurnEndedAt="T2",
                                    lastTurnPreview="Shall I?")])
        second = court.start()
        second.until("worker-1: waiting for an answer (Shall I?)")
        second.until("watching the hand and 1 worker; 1 needs a person")
        second.stop()

        third = court.start()
        third.until("watching the hand and 1 worker; 1 needs a person")
        third.settle(0.6)
        self.assertEqual(
            [line for line in third.lines if "waiting for an answer" in line], [])

    def test_no_hand_exits_with_the_court_line(self):
        court = self.court_at([shard()])
        watcher = court.start()
        watcher.until("no hand found")
        self.assertNotIn("/", watcher.lines[-1])       # no path of one repository
        self.assertEqual(watcher.stop(), 1)
        done = court.run_once()
        self.assertEqual(done.returncode, 1)
        self.assertIn("no hand found", done.stdout)

    def test_a_missing_settings_file_is_said_once(self):
        court = self.court_at()
        os.remove(court.config)
        watcher = court.start()
        watcher.until("GitHub: 0 open PRs")
        line = "no court-watch.json: watching no workflows and no notes"
        self.assertEqual(watcher.lines.count(line), 1)
        watcher.stop()
        self.assertEqual(court.run_once().stdout.splitlines().count(line), 1)

    def test_a_missing_notes_marker_warns_once_and_recovers(self):
        court = self.court_at(config={"notes": {"file": "N.md", "start": "## A",
                                                "end": "## B"}})
        court.write("repo/N.md", "## A\n- a\n")
        watcher = court.start()
        watcher.until("WARN: can't find the end marker")
        court.write("repo/N.md", "## A\n- a\n## B\n")
        watcher.until("notes: reading again", timeout=20)
        self.assertEqual(len([line for line in watcher.lines if "marker" in line]), 1)
        watcher.stop()

    def test_a_version_3_state_is_upgraded_without_a_word(self):
        court = self.court_at()
        court.write("state.json", json.dumps({"version": 3, "sources": {}}))
        watcher = court.start()
        watcher.until("GitHub: 0 open PRs")
        self.assertNotIn("WARN", "\n".join(watcher.lines))
        watcher.stop()

    def test_a_missing_gem_exits_with_the_reason(self):
        court = self.court_at()
        court.write("data/gems.json", json.dumps({"gems": []}))
        watcher = court.start()
        watcher.until("no open Crystl gem")
        self.assertEqual(watcher.stop(), 1)


if __name__ == "__main__":
    unittest.main()
