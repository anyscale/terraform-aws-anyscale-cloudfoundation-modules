#!/usr/bin/env bash
# Watch the Crystl Court's hand, and the workers it leads, from any terminal.
#
#   .crystl/scripts/watch-hand.sh    # one line per status change; Ctrl-C stops it
#
# It prints status changes and the reports workers send the hand with
# `crystl notify`. It also starts watch-github.sh, which reports this
# repository's pull requests, CI results and release tags; without a working `gh`
# that warns and the rest carries on. Both only read from Crystl and GitHub.
#
# There is no state file. Each start prints the current statuses and then only
# changes, so changes made while it is off are not reported.
#
# A lock, .crystl/watch-hand.lock (gitignored, and the only file written), allows
# one copy per checkout, which means one per gem.
#
# If the event stream ends, the Crystl part starts again, and the script gives up
# after 5 failures in a row. If Crystl can't be read at the first start, it exits
# at once.
set -euo pipefail

if [[ "$#" -ne 0 ]]; then
  echo "usage: $(basename "$0")" >&2
  exit 2
fi

for tool in crystl jq git perl ps; do
  command -v "${tool}" >/dev/null || { echo "${tool} is required" >&2; exit 1; }
done

RETRY_DELAY=5   # seconds before trying again
MAX_FAILURES=5  # in a row
HEALTHY=300     # a run this long, in seconds, resets the count
GRACE=2         # seconds between asking processes to stop and killing them
HEARTBEAT=1800

say() { printf '%s %s\n' "$(date +%H:%M:%S)" "$*"; }

# Find the gem by path, as court-up.sh does: the gem is the main checkout, even
# when this runs from a worktree.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GIT_DIR_COMMON="$(git -C "${SCRIPT_DIR}" rev-parse --path-format=absolute --git-common-dir)"
MAIN_ROOT="$(cd "${GIT_DIR_COMMON}/.." && pwd)"
LOCK="${MAIN_ROOT}/.crystl/watch-hand.lock"
SCRIPT="${SCRIPT_DIR}/$(basename "${BASH_SOURCE[0]}")"

# The lock is an flock on file descriptor 9 (taken with perl, as macOS has no
# flock command). The system drops it when this process dies, however it dies, so
# it can't go stale. Only this process has it: everything else runs under
# supervise(), which closes 9. The file holds the owner's process id, for the
# message, and is never removed.
exec 9>>"${LOCK}"
if ! perl -MFcntl=:flock -e 'open(my $lock, ">&=", 9) or die; flock($lock, LOCK_EX | LOCK_NB) or exit 1'; then
  # The owner may not have written its id yet.
  for _ in 1 2 3; do
    owner="$(cat "${LOCK}")"
    [[ -z "${owner}" ]] || ! kill -0 "${owner}" 2>/dev/null || break
    sleep 1
  done
  say "WARN: already running in this checkout as process ${owner:-unknown}" >&2
  exit 1
fi
echo "$$" >"${LOCK}"

# A row is "id name status reason", tab-separated. The shard list and the event
# stream name their fields differently, so both are mapped onto row().
# shellcheck disable=SC2016 # the $names are jq variables
JQ_ROW='
  def clean: tostring | gsub("[\\p{Cc}\\p{Cf}\\p{Zl}\\p{Zp}]+"; " ");
  def row($id; $name; $status; $waiting; $blocked):
    [ $id, ($name // "?" | clean),
      (if $waiting then "waiting for input" elif $blocked then "blocked" else $status | clean end),
      ([$blocked | objects | (.reason // .class), .detail | strings | clean] | join(": "))
    ] | join("\t");
'

# Read the hand's id into HAND and the current rows into CURRENT. On failure,
# leave the reason in PROBLEM.
read_court() {
  local gems gem shards
  PROBLEM="can't read gems from Crystl"
  gems="$(crystl gems --json)" || return 1
  PROBLEM="can't parse the gem list from Crystl"
  gem="$(jq -r --arg path "${MAIN_ROOT}" 'first(.gems[] | select(.path == $path) | .id) // empty' <<<"${gems}" 2>/dev/null)" \
    || return 1
  PROBLEM="no open Crystl gem for ${MAIN_ROOT}; open it in Crystl first"
  [[ -n "${gem}" ]] || return 1
  PROBLEM="can't read shards from Crystl"
  shards="$(crystl shards --gem "${gem}" --json)" || return 1
  PROBLEM="can't parse the shard list from Crystl"
  HAND="$(jq -r '[.[] | select(.hero.avatarId == "hand" and (.isolated | not))]
    | sort_by(.isCourtHand | not) | .[0].id // empty' <<<"${shards}" 2>/dev/null)" || return 1
  CURRENT="$(jq -r --arg hand "${HAND}" "${JQ_ROW}"'
    .[] | select(.id == $hand or .lead.id == $hand) | select(.agentStatus)
    | row(.id; .name; .agentStatus; .awaitingInput; .blocked)' <<<"${shards}" 2>/dev/null)" || return 1
  PROBLEM="no hand found; start the court with .crystl/scripts/court-up.sh"
  [[ -n "${HAND}" ]]
}

# What was last printed for each shard.
CACHE=""

# Print a row if it differs from the last one printed for that shard.
report() {
  local id="$1" name="$2" status="$3" reason="${4:-}" row
  row="${id}"$'\t'"${name}"$'\t'"${status}"$'\t'"${reason}"
  case $'\n'"${CACHE}"$'\n' in
    *$'\n'"${row}"$'\n'*) return 0 ;;
  esac
  CACHE="$( { grep -v "^${id}"$'\t' <<<"${CACHE}" || true; printf '%s\n' "${row}"; } | sed '/^$/d')"
  say "${name}: ${status}${reason:+ (${reason})}"
}

report_current() {
  local id name status reason
  while IFS=$'\t' read -r id name status reason; do
    [[ -z "${id}" ]] || report "${id}" "${name}" "${status}" "${reason}"
  done <<<"${CURRENT}"
}

# The event stream as rows. Without --lead, which would leave out the hand itself.
stream_rows() {
  crystl events --any --type agent_status_changed,worker_notify </dev/null |
    jq -Rr --unbuffered --arg hand "${HAND}" "${JQ_ROW}"'
      fromjson? | objects | .type as $type | .data | objects
      | if $type == "agent_status_changed"
          and (.shard_id == $hand or .lead_shard_id == $hand) and .agent_status
        then row(.shard_id; .shard; .agent_status; .awaiting_input; .blocked)
        elif $type == "worker_notify" and .lead_shard_id == $hand
        then ["notify", (.shard // "?" | clean),
              ([.kind // "message", (.text // empty | select(. != ""))] | map(clean) | join(": "))[0:200]]
             | join("\t")
        else empty end'
}

# Follow the stream, and start again when it ends. CACHE lives on in this shell,
# so only what differs from the last line printed for a shard is printed again.
watch_crystl() {
  local failures=0 started id name status reason
  while true; do
    started=${SECONDS}
    while IFS=$'\t' read -r id name status reason; do
      if [[ "${id}" == "notify" ]]; then
        say "${name} notify ${status}"
      else
        report "${id}" "${name}" "${status}" "${reason}"
      fi
    done < <(stream_rows)
    PROBLEM="the Crystl event stream ended"

    while true; do
      [[ $((SECONDS - started)) -lt "${HEALTHY}" ]] || failures=0
      failures=$((failures + 1))
      if [[ "${failures}" -ge "${MAX_FAILURES}" ]]; then
        say "WARN: ${PROBLEM}; giving up after ${failures} failures in a row. Start it again with: $(printf '%q' "${SCRIPT}")" >&2
        exit 1
      fi
      say "WARN: ${PROBLEM}; trying again in ${RETRY_DELAY}s" >&2
      sleep "${RETRY_DELAY}"
      started=${SECONDS}
      ! read_court || break
    done
    report_current
  done
}

# Print the current statuses, start the GitHub watcher, which keeps running while
# the Crystl part starts again, and follow the stream.
watch() {
  PROBLEM=""
  if ! read_court; then
    say "WARN: ${PROBLEM}" >&2
    exit 1
  fi
  say "watching the hand and its workers"
  report_current
  "${BASH}" "${SCRIPT_DIR}/watch-github.sh" </dev/null &
  watch_crystl
}

# Whether the script is still running. Not `kill -0`, which also succeeds for one
# that has exited but that its caller hasn't waited for yet.
script_runs() {
  local state
  state="$(ps -o stat= -p "$$")" && [[ "${state}" != *Z* ]]
}

# Runs watch() in a process group of its own, and stops that group when watch()
# gives up or the script is gone, however it died. It only ever signals its own
# group (`kill 0`), so a reused process id can't be hit.
supervise() {
  local work status=0 beat=${SECONDS}
  watch &
  work=$!
  while script_runs && kill -0 "${work}" 2>/dev/null; do
    sleep 1
    if ((SECONDS - beat >= HEARTBEAT)) && script_runs; then
      say "heartbeat: still watching" || true
      beat=${SECONDS}
    fi
  done
  kill -0 "${work}" 2>/dev/null || wait "${work}" || status=$?
  trap '' TERM
  kill -TERM 0
  # Whatever ignored that is killed, after this shell has gone.
  { sleep "${GRACE}" && kill -KILL 0; } >/dev/null 2>&1 </dev/null &
  exit "${status}"
}

trap 'exit 0' INT
trap 'exit 143' TERM HUP
trap '' TTOU # so that a terminal set to `tostop` doesn't freeze the output

# Job control, just for this line, gives the job its own process group. Ctrl-C
# then reaches only this shell, and supervise() stops the rest.
set -m
supervise 9>&- &
supervisor=$!
set +m

status=0
wait "${supervisor}" || status=$?
exit "${status}"
