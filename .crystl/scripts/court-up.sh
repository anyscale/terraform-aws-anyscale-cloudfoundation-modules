#!/usr/bin/env bash
# Start, restart, or stop this repo's Crystl Court from any terminal.
#
#   .crystl/scripts/court-up.sh            # stop any running court, then start a crown and a hand
#   .crystl/scripts/court-up.sh --full     # the same, and seat every officer too
#   .crystl/scripts/court-up.sh --down     # stop the court
#   .crystl/scripts/court-up.sh --dry-run  # show the plan only; combines with the others
#
# Goals and officers come from .crystl/court.json. The crown and the hand are
# .crystl/heroes/crown.json and hand.json, which override Crystl's built-in ones.
# Crystl 2.339.0 passes on a hero file's charter but not its instructions, so each
# hero's charter tells it to read them. The goal, the crown's first message, does too.
# Isolated worktrees are never closed, because they may hold unmerged work.
set -euo pipefail

usage() {
  echo "usage: $(basename "$0") [--full | --down] [--dry-run]" >&2
  exit 2
}

PROFILE="default"
DOWN=0
DRY_RUN=0
for arg in "$@"; do
  case "${arg}" in
    --full) PROFILE="full" ;;
    --down) DOWN=1 ;;
    --dry-run) DRY_RUN=1 ;;
    *) usage ;;
  esac
done
[[ "${DOWN}" -eq 1 && "${PROFILE}" == "full" ]] && usage

for tool in crystl jq git; do
  command -v "${tool}" >/dev/null || { echo "${tool} is required" >&2; exit 1; }
done

# Inside a shard, convene would crown that shard instead of summoning a crown.
# Crystl identifies the caller by any of these, so unset them all.
CALLER_ID="${CRYSTL_SESSION_ID:-}"
unset CRYSTL_SHARD CRYSTL_SESSION_ID CRYSTL_TTY

# Find the gem by path: its name can differ from the directory's, and the
# caller may be in another gem. The gem is the main checkout, even when this
# runs from a worktree.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GIT_DIR_COMMON="$(git -C "${SCRIPT_DIR}" rev-parse --path-format=absolute --git-common-dir)"
MAIN_ROOT="$(cd "${GIT_DIR_COMMON}/.." && pwd)"
COURT_JSON="${MAIN_ROOT}/.crystl/court.json"
[[ -f "${COURT_JSON}" ]] || { echo "${COURT_JSON} not found" >&2; exit 1; }

GEMS="$(crystl gems --json)"
GEM="$(jq -r --arg path "${MAIN_ROOT}" 'first(.gems[] | select(.path == $path) | .id) // empty' <<<"${GEMS}")"
if [[ -z "${GEM}" ]]; then
  echo "No open Crystl gem for ${MAIN_ROOT}; open it in Crystl first" >&2
  exit 1
fi

SHARDS="$(crystl shards --gem "${GEM}" --json)"

# Crystl treats any anointed shard as the hand, and `crystl court end` closes
# it. Stop if that would be a shard this court didn't start.
foreign="$(jq -r '.[] | select((.isOrchestrator or .isCourtHand) and .hero.avatarId != "hand") | .name' <<<"${SHARDS}")"
if [[ -n "${foreign}" ]]; then
  echo "These shards hold the hand role but are not the court's hand:" >&2
  echo "${foreign}" >&2
  echo "Ending the court could close them. Close them yourself first, then run this again." >&2
  exit 1
fi

# The court's shards, as "id name" lines: the crown, the hand, and officers
# that were seated or that the hand started. Any crown or hand matches, even one
# you summoned yourself. Other heroes you summoned and isolated worktrees don't.
SEATS="$(jq -r --slurpfile court "${COURT_JSON}" '
  [$court[0].profiles[].officers[].hero] as $officers
  | .[]
  | select(.isolated | not)
  | .hero.avatarId as $hero
  | select($hero == "crown" or $hero == "hand"
      or (($officers | index($hero)) != null
          and (.isCourtOfficer or .lead.hero.avatarId == "hand")))
  | "\(.id) \(.name)"' <<<"${SHARDS}")"

if [[ -n "${CALLER_ID}" ]] && grep -q "^${CALLER_ID} " <<<"${SEATS}"; then
  echo "This shard is part of the court and would be closed; run this from another terminal" >&2
  exit 1
fi

# Start the hand and give it its role, so that `convene` below finds it seated.
# Giving the role types a long briefing into the shard. Left to `convene`, that
# can happen before the agent runs: the shell then gets the briefing, with the
# agent's launch command stuck to its end, and stops at an open quote. So wait
# for the agent first.
start_hand() {
  local hand try out
  echo "==> Starting the hand"
  hand="$(crystl hero summon hand --gem "${GEM}" --standing --json | jq -r '.id // empty')"
  [[ -n "${hand}" ]] || { echo "Crystl didn't return the hand's shard id" >&2; exit 1; }

  for ((try = 1; ; try++)); do
    ! crystl shards --gem "${GEM}" --json |
      jq -e --arg id "${hand}" 'any(.[]; .id == $id and .agentStatus and (.bareShell | not))' >/dev/null || break
    if [[ "${try}" -eq 60 ]]; then
      echo "The hand's agent didn't start within 2 minutes. Its screen:" >&2
      crystl screen --gem "${GEM}" --shard "${hand}" >&2 || true
      exit 1
    fi
    sleep 2
  done

  # Crystl can still refuse for a moment while the agent finishes starting.
  for ((try = 1; ; try++)); do
    ! out="$(crystl anoint --gem "${GEM}" --shard "${hand}" 2>&1)" || break
    if [[ "${try}" -eq 20 ]]; then
      echo "Crystl wouldn't give the hand its role: ${out}" >&2
      exit 1
    fi
    sleep 3
  done
}

if [[ "${DRY_RUN}" -eq 1 ]]; then
  echo "==> Court shards that would be closed:"
  if [[ -n "${SEATS}" ]]; then cut -d' ' -f2- <<<"${SEATS}"; else echo "none"; fi
  if [[ "${DOWN}" -eq 0 ]]; then
    echo "==> Then:"
    crystl court convene --gem "${GEM}" --profile "${PROFILE}" --dry-run
  fi
  exit 0
fi

if [[ -n "${SEATS}" ]]; then
  # Crystl won't close a gem's last shard, so leave a plain shell behind.
  if [[ "$(jq length <<<"${SHARDS}")" -eq "$(wc -l <<<"${SEATS}")" ]]; then
    echo "==> Opening a plain shell, because Crystl won't close a gem's last shard"
    crystl shard create --gem "${GEM}" --crystal-name court-keepalive --command ":"
  fi
fi

if jq -e 'any(.[]; .isCrown or .isCourtHand or .isOrchestrator or .isCourtOfficer)' <<<"${SHARDS}" >/dev/null; then
  echo "==> Ending the running court"
  crystl court end --gem "${GEM}" --force
fi

# `court end` closes most seats; close whatever is left.
if [[ -n "${SEATS}" ]]; then
  REMAINING="$(crystl shards --gem "${GEM}" --json | jq -r '.[].id')"
  while read -r id name; do
    grep -qxF "${id}" <<<"${REMAINING}" || continue
    echo "==> Closing ${name}"
    crystl shard close --gem "${GEM}" --shard "${id}"
  done <<<"${SEATS}"
fi

if [[ "${DOWN}" -eq 0 ]]; then
  start_hand
  echo "==> Convening the court"
  crystl court convene --gem "${GEM}" --profile "${PROFILE}"
fi

crystl court status --gem "${GEM}"
