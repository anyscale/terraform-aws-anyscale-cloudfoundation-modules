#!/bin/sh
# Run the court watch's tests: stand-in crystl and gh, no network, no live
# Crystl. The files are independent, so they run side by side. Each keeps its
# own log and its own exit code; a file still running after LIMIT seconds is
# stopped by the pid this script recorded.
set -u
cd "$(dirname "$0")"
LIMIT=${COURT_TEST_LIMIT:-120}
modules="test_court_watch test_court_watch_e2e test_court_watch_once
         test_court_watch_stream test_court_watch_signals"
logs=${TMPDIR:-/tmp}/court-watch-tests.$$
mkdir -p "$logs" || exit 1
trap 'rm -rf "$logs"' EXIT INT TERM

status=0
pids=""
for module in $modules; do
    /usr/bin/python3 -m unittest "$module" > "$logs/$module.log" 2>&1 &
    pids="$pids $!"
    eval "pid_$module=$!"
done
( sleep "$LIMIT"
  for pid in $pids; do
      # only a process that is still this script's own child may be stopped
      if [ "$(ps -o ppid= -p "$pid" 2>/dev/null | tr -d ' ')" = "$$" ]; then
          kill -TERM "$pid" 2>/dev/null
      fi
  done ) &
watchdog=$!

failed=""
for module in $modules; do
    eval "pid=\$pid_$module"
    if wait "$pid"; then
        echo "$module: $(grep -E '^Ran ' "$logs/$module.log" | tail -1)"
    else
        status=1
        failed="$failed $module"
        echo "$module: FAILED"
    fi
done
kill -TERM "$watchdog" 2>/dev/null
wait "$watchdog" 2>/dev/null

for module in $failed; do
    echo "=== $module ==="
    cat "$logs/$module.log"
done
exit $status
