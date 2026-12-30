"""End-to-end tests for the watch's Crystl event stream.

The real script runs as a child process against a stand-in `crystl`: no
network and no live Crystl.
"""
import json
import os
import signal
import unittest

from harness import CourtTest, GEM, HAND


class StreamTests(CourtTest):
    def report(self, court, **data):
        data.setdefault("shard", "worker-1")
        data.setdefault("lead_shard_id", HAND)
        data.setdefault("gem_id", GEM)
        return json.dumps({"type": "worker_notify", "data": data}) + "\n"

    def test_a_report_from_a_worker_prints(self):
        court = self.court_at()
        court.write("data/events.jsonl",
                    self.report(court, kind="done", text="finished the change"))
        watcher = court.start()
        watcher.until("worker-1 notify done: finished the change")
        self.assertEqual(watcher.stop(signal.SIGINT), 0)

    def test_the_event_stream_ending_and_coming_back(self):
        court = self.court_at()
        os.remove(os.path.join(court.data, "events.jsonl"))
        watcher = court.start()
        watcher.until("WARN: the Crystl event stream ended")
        lines = watcher.settle(1.0)
        self.assertEqual(len([line for line in lines if line.startswith("WARN:")]), 1)
        court.write("data/events.jsonl",
                    self.report(court, kind="blocked", text="no quota"))
        watcher.until("worker-1 notify blocked: no quota")
        watcher.stop()

    def test_a_stream_that_keeps_ending_says_so_once(self):
        court = self.court_at()
        os.remove(os.path.join(court.data, "events.jsonl"))
        watcher = court.start()
        watcher.until("WARN: the Crystl event stream ended")
        lines = watcher.settle(3.0)
        self.assertEqual(len([line for line in lines if line.startswith("WARN:")]), 1)
        self.assertNotIn("reading again", "\n".join(lines))
        watcher.stop()


if __name__ == "__main__":
    unittest.main()
