#!/usr/bin/env bash
# Watch the Crystl Court's hand, and the workers it leads, from any terminal.
#
#   .crystl/scripts/watch-hand.sh    # one line per status change; Ctrl-C stops it
#
# It prints status changes and the reports workers send the hand with
# `crystl notify`. It also starts watch-github.sh, which reports this
# repository's pull requests, CI results and release tags; without a working `gh`
# that warns and the rest carries on.
#
# The first run prints the current statuses. Later runs print only what changed
# since the last one, using .crystl/watch-hand.state and watch-github.state (both
# gitignored), the only files written. It only reads from Crystl and GitHub. It
# exits non-zero if Crystl can't be read at startup or the event stream ends; run
# it again to resume.
set -euo pipefail

if [[ "$#" -ne 0 ]]; then
  echo "usage: $(basename "$0")" >&2
  exit 2
fi

for tool in crystl jq git pgrep; do
  command -v "${tool}" >/dev/null || { echo "${tool} is required" >&2; exit 1; }
done

say() { printf '%s %s\n' "$(date +%H:%M:%S)" "$*"; }
die() { say "WARN: $*" >&2; exit 1; }

# Find the gem by path, as court-up.sh does: the gem is the main checkout, even
# when this runs from a worktree.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GIT_DIR_COMMON="$(git -C "${SCRIPT_DIR}" rev-parse --path-format=absolute --git-common-dir)"
MAIN_ROOT="$(cd "${GIT_DIR_COMMON}/.." && pwd)"
STATE="${MAIN_ROOT}/.crystl/watch-hand.state"

GEMS="$(crystl gems --json)" || die "can't read gems from Crystl"
GEM="$(jq -r --arg path "${MAIN_ROOT}" 'first(.gems[] | select(.path == $path) | .id) // empty' <<<"${GEMS}" 2>/dev/null)" \
  || die "can't parse the gem list from Crystl"
[[ -n "${GEM}" ]] || die "no open Crystl gem for ${MAIN_ROOT}; open it in Crystl first"

SHARDS="$(crystl shards --gem "${GEM}" --json)" || die "can't read shards from Crystl"
HAND="$(jq -r '[.[] | select(.hero.avatarId == "hand" and (.isolated | not))]
  | sort_by(.isCourtHand | not) | .[0].id // empty' <<<"${SHARDS}" 2>/dev/null)" \
  || die "can't parse the shard list from Crystl"
[[ -n "${HAND}" ]] || die "no hand found; start the court with .crystl/scripts/court-up.sh"

# A row is "id name status reason", tab-separated. The shard list and the event
# stream name their fields differently, so both are mapped onto row().
# shellcheck disable=SC2016 # the $names are jq variables
JQ_ROW='
  def clean: tostring | gsub("[[:cntrl:]]+"; " ");
  def row($id; $name; $status; $waiting; $blocked):
    [ $id, ($name // "?" | clean),
      (if $waiting then "waiting for input" elif $blocked then "blocked" else $status | clean end),
      ([$blocked | objects | (.reason // .class), .detail | strings | clean] | join(": "))
    ] | join("\t");
'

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
  printf 'watch-hand %s\n%s\n' "${HAND}" "${CACHE}" >"${STATE}" \
    || say "WARN: can't write the state file; a restart will repeat lines" >&2
}

# A state file from another hand, or one that doesn't parse, counts as a first run.
if [[ -f "${STATE}" && "$(head -n 1 "${STATE}")" == "watch-hand ${HAND}" ]] &&
  ! sed 1d "${STATE}" | LC_ALL=C grep -qvE $'^[0-9A-Fa-f-]+\t[^\t]+\t[^\t]+\t[^\t]*$'; then
  CACHE="$(sed 1d "${STATE}")"
fi

CURRENT="$(jq -r --arg hand "${HAND}" "${JQ_ROW}"'
  .[] | select(.id == $hand or .lead.id == $hand) | select(.agentStatus)
  | row(.id; .name; .agentStatus; .awaitingInput; .blocked)' <<<"${SHARDS}" 2>/dev/null)" \
  || die "can't parse the shard list from Crystl"

say "watching the hand and its workers"
while IFS=$'\t' read -r id name status reason; do
  [[ -z "${id}" ]] || report "${id}" "${name}" "${status}" "${reason}"
done <<<"${CURRENT}"

# Stop the stream, the heartbeat and the GitHub watcher, with everything they
# started, however the script ends. Each parent is listed before its children.
# shellcheck disable=SC2329 # both are run by the EXIT trap
descendants() {
  local pid
  for pid in $(pgrep -P "$1"); do
    echo "${pid}"
    descendants "${pid}"
  done
}
# shellcheck disable=SC2329
stop_all() {
  local pids
  pids="$(descendants "$$")"
  # shellcheck disable=SC2086 # one argument per process id
  [[ -z "${pids}" ]] || kill ${pids} 2>/dev/null || true
}
trap stop_all EXIT
trap 'exit 0' INT
trap 'exit 143' TERM HUP

(
  trap 'kill "${nap:-}" 2>/dev/null; exit 0' TERM
  while true; do
    sleep 1800 &
    nap=$!
    wait "${nap}"
    say "heartbeat: still watching"
  done
) &

"${BASH}" "${SCRIPT_DIR}/watch-github.sh" "${MAIN_ROOT}/.crystl/watch-github.state" </dev/null &

# In the background so that a signal interrupts `wait` at once. Without --lead,
# which would leave out the hand itself.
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
      else empty end' |
  while IFS=$'\t' read -r id name status reason; do
    if [[ "${id}" == "notify" ]]; then
      say "${name} notify ${status}"
    else
      report "${id}" "${name}" "${status}" "${reason}"
    fi
  done &
wait "$!" || true

die "the Crystl event stream ended; run this again to resume"
