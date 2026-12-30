"""End-to-end tests for --once: everything open now, no lock, no state."""
import json
import os
import unittest

from harness import CourtTest, GEM, hand, page, shard


class OnceTests(CourtTest):
    def test_once_prints_what_is_open_now_and_writes_nothing(self):
        court = self.court_at()
        watcher = court.start()
        watcher.until("watching the hand")
        done = court.run_once("--state", court.state + ".unused")
        self.assertEqual(done.returncode, 0)
        self.assertIn("watching the hand and 1 worker", done.stdout)
        self.assertNotIn("already running", done.stdout)
        self.assertFalse(os.path.exists(court.state + ".unused"))
        watcher.stop()

    def test_once_reports_a_failing_workflow(self):
        court = self.court_at(config={"workflows": [{"file": "main.yml"}],
                                      "ignoreChecks": []})
        court.write("data/runs-main.yml.json", json.dumps([{
            "databaseId": 2, "attempt": 1, "conclusion": "failure",
            "headBranch": "main", "workflowName": "CI"}]))
        done = court.run_once()
        self.assertEqual(done.returncode, 0)
        self.assertIn("main.yml: failing (main)", done.stdout)
        self.assertIn("GitHub: 0 open PRs", done.stdout)

    def test_once_shows_an_open_card_and_a_question(self):
        court = self.court_at([hand(), shard(lastTurnShape="asked",
                                            lastTurnEndedAt="T1",
                                            lastTurnPreview="Shall I?")])
        court.write("data/askuser.json", json.dumps({"askuser": [{
            "id": "143", "gem_id": GEM, "gem": court.repo, "shard": "hand-1",
            "questions": [{"header": "PR #7", "question": "Post it?"}]}]}))
        done = court.run_once()
        self.assertIn("question 143 (hand-1): Post it?", done.stdout)
        self.assertIn("worker-1: waiting for an answer (Shall I?)", done.stdout)

    def test_once_shows_a_merge_conflict(self):
        court = self.court_at()
        court.write("data/github.json",
                    json.dumps([page(prs=[(9, "A change")], conflicts=(9,))]))
        done = court.run_once()
        self.assertEqual(done.returncode, 0)
        self.assertIn("PR #9: merge conflict (A change)", done.stdout)

    def test_once_says_when_the_cards_cannot_be_read(self):
        court = self.court_at()
        court.write("data/askuser.json", "not json")
        done = court.run_once()
        self.assertEqual(done.returncode, 0)
        self.assertIn("WARN: can't read the approval and question cards", done.stdout)
        self.assertIn("watching the hand", done.stdout)


if __name__ == "__main__":
    unittest.main()
