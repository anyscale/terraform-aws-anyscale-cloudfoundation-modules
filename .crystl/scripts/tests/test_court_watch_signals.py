"""End-to-end tests for the watch's own process: lock, signals, state, failures.

The real script runs as a child process against stand-in `crystl` and `gh`
commands: no network, no real lock, no real state.
"""
import json
import os
import signal
import time
import unittest

from harness import cw, CourtTest, hand, shard


class LockTests(CourtTest):
    def test_the_lock_holds_one_copy(self):
        court = self.court_at()
        watcher = court.start()
        watcher.until("watching the hand")
        second = court.start()
        second.until("already running in this checkout")
        self.assertEqual(second.stop(signal.SIGINT), 1)
        self.assertEqual(watcher.stop(signal.SIGINT), 0)

    def test_term_frees_the_lock(self):
        court = self.court_at()
        watcher = court.start()
        watcher.until("watching the hand")
        self.assertEqual(watcher.stop(), 143)
        self.assertEqual([line for line in watcher.lines if line.startswith("WARN:")], [],
                         "a stop while waiting was reported as a fault")
        handle, owner = cw.take_lock(court.lock)
        self.assertIsNotNone(handle, "the lock was kept by a stopped watch")
        handle.close()

    def test_hup_frees_the_lock(self):
        court = self.court_at()
        watcher = court.start()
        watcher.until("watching the hand")
        self.assertEqual(watcher.stop(signal.SIGHUP), 143)
        self.assertEqual([line for line in watcher.lines if line.startswith("WARN:")], [])
        handle, owner = cw.take_lock(court.lock)
        self.assertIsNotNone(handle, "the lock was kept by a stopped watch")
        handle.close()


class ChildTests(CourtTest):
    def test_hup_stops_a_slow_gh_instead_of_waiting_for_it(self):
        court = self.court_at()
        court.slow_gh()
        watcher = court.start()
        watcher.until("watching the hand")
        started = os.path.join(court.data, "gh-started")
        deadline = time.time() + 10
        while not os.path.exists(started):
            self.assertLess(time.time(), deadline, "gh never started")
            time.sleep(0.05)
        self.assertEqual(watcher.stop(signal.SIGHUP), 143)
        time.sleep(1.0)
        self.assertFalse(os.path.exists(os.path.join(court.data, "gh-done")),
                         "a gh child outlived the watch")

    def test_a_closed_output_stops_the_watch(self):
        court = self.court_at()
        watcher = court.start()
        watcher.until("watching the hand")
        watcher.process.stdout.close()            # the crown's reader has gone
        started = time.time()
        self.assertEqual(watcher.process.wait(timeout=15), 0)
        self.assertLess(time.time() - started, 10)
        handle, owner = cw.take_lock(court.lock)
        self.assertIsNotNone(handle, "a closed output left the lock held")
        handle.close()


class StateTests(CourtTest):
    def test_a_damaged_state_file_is_reported_and_rebuilt(self):
        court = self.court_at()
        with open(court.state, "w", encoding="utf-8") as handle:
            handle.write("{nope")
        watcher = court.start()
        watcher.until("WARN: the state file could not be read")
        watcher.until("watching the hand")
        watcher.stop()
        self.assertIsNone(cw.load_state(court.state)[1])

    def test_a_state_from_another_shape_is_reported(self):
        court = self.court_at()
        with open(court.state, "w", encoding="utf-8") as handle:
            json.dump({"version": cw.STATE_VERSION + 1, "sources": {}}, handle)
        watcher = court.start()
        watcher.until("WARN: the state file is from an older version")
        watcher.stop()

    def test_a_kill_during_a_save_leaves_a_readable_state(self):
        court = self.court_at()
        for _ in range(3):
            watcher = court.start()
            watcher.until("watching the hand")
            court.shards([hand(), shard(awaitingInput=True)])
            time.sleep(0.2)
            watcher.process.kill()
            watcher.process.wait(timeout=10)
            state, problem = cw.load_state(court.state)
            self.assertIsNone(problem, "a kill during a save broke the state")
            self.assertIn("sources", state)


class FatalTests(CourtTest):
    def test_a_fatal_config_error_stops_with_one_line(self):
        court = self.court_at()
        with open(court.config, "w", encoding="utf-8") as handle:
            json.dump({"workflows": [{"file": "a.yml", "path": "x"}]}, handle)
        watcher = court.start()
        lines = watcher.until("STOPPED:")
        stopped = [line for line in lines if line.startswith("STOPPED:")]
        self.assertEqual(len(stopped), 1)
        self.assertIn('unknown key "path"', stopped[0])
        self.assertEqual(watcher.stop(), 2)

    def test_a_save_that_fails_stops_the_watch(self):
        court = self.court_at()
        home = os.path.join(court.base, "state")
        os.makedirs(home)
        os.chmod(home, 0o500)                    # the state cannot be written
        state = os.path.join(home, "state.json")
        try:
            watcher = court.start(state=state)
            lines = watcher.until("STOPPED:", timeout=20)
        finally:
            os.chmod(home, 0o700)
        stopped = [line for line in lines if line.startswith("STOPPED:")]
        self.assertEqual(len(stopped), 1)
        self.assertIn("cannot write the state file", stopped[0])
        self.assertEqual(watcher.stop(), 2)


if __name__ == "__main__":
    unittest.main()
