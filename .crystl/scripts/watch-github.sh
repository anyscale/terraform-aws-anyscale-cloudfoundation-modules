#!/usr/bin/env bash
# Print this repository's GitHub changes: pull requests opened, merged, closed or
# given new commits, CI results, and release tags. watch-hand.sh starts it.
#
#   .crystl/scripts/watch-github.sh
#
# It only reads from GitHub, with `gh`, and writes no file. It prints the current
# results when it starts and then changes, which it remembers only while running.
set -euo pipefail

if [[ "$#" -ne 0 ]]; then
  echo "usage: $(basename "$0")" >&2
  exit 2
fi
PARENT="${PPID}"
INTERVAL=90
WARN_AFTER=3

say() { printf '%s %s\n' "$(date +%H:%M:%S)" "$*"; }

command -v gh >/dev/null || { say "WARN: gh is not installed; not watching GitHub"; exit 0; }
export GH_PROMPT_DISABLED=1

# gh finds the repository from the checkout this script is in.
cd "$(dirname "${BASH_SOURCE[0]}")"

# gh, given up on after a minute so that a hung request can't stop the polling.
# macOS has no `timeout`.
gh_read() { perl -e 'alarm 60; exec @ARGV' gh "$@" 2>/dev/null </dev/null; }

# One request for the default branch, every open pull request and the tags.
# shellcheck disable=SC2016 # the $names are GraphQL variables
QUERY='
query($owner: String!, $repo: String!) {
  repository(owner: $owner, name: $repo) {
    defaultBranchRef { name target { ... on Commit { ...checks } } }
    pullRequests(states: OPEN, first: 100) {
      nodes { number title headRefOid commits(last: 1) { nodes { commit { ...checks } } } }
    }
    refs(refPrefix: "refs/tags/", first: 100, orderBy: {field: TAG_COMMIT_DATE, direction: DESC}) {
      nodes { name }
    }
  }
}
fragment checks on Commit {
  statusCheckRollup { contexts(first: 100) { pageInfo { hasNextPage } nodes {
    ... on CheckRun { name status conclusion databaseId checkSuite { workflowRun { workflow { name } } } }
    ... on StatusContext { context state }
  } } }
}'

# Titles, check names and tags can come from anyone, so clean() removes control
# and invisible formatting characters. ci is "pass", "fail" or, while there is no
# finished result, null. The Buildkite status is ignored (see AGENTS.md).
# shellcheck disable=SC2016 # the $names are jq variables
NORMALISE='
  def clean($max): tostring | gsub("[\\p{Cc}\\p{Cf}\\p{Zl}\\p{Zp}]+"; " ") | .[0:$max];
  def result:
    if .status then
      if .status != "COMPLETED" or (.conclusion | IN("CANCELLED", "STALE")) then null
      elif .conclusion | IN("SUCCESS", "NEUTRAL", "SKIPPED") then "pass"
      else "fail" end
    elif .state == "SUCCESS" then "pass"
    elif .state | IN("FAILURE", "ERROR") then "fail"
    else null end;
  # Only the first 100 checks are read, which is not enough to call it a pass.
  def checks:
    (.statusCheckRollup.contexts.pageInfo.hasNextPage == true) as $more
    | [ .statusCheckRollup.contexts.nodes[]?
      | select((.context // "") | startswith("buildkite/") | not)
      | { key: [.checkSuite.workflowRun.workflow.name // "", .name // .context],
          id: (.databaseId // 0), name: (.name // .context), result: result } ]
    | group_by(.key) | map(max_by(.id))   # a re-run replaces the earlier run
    | [ .[] | select(.result == "fail") | .name ] as $failed
    | if $failed != [] then {ci: "fail", failed: ($failed | join(", ") | clean(80))}
      elif . == [] or any(.[]; .result == null) or $more then {ci: null}
      else {ci: "pass"} end;
  # A partial reply is a failed read: it could show a result that is not there.
  select((has("errors") | not)
    and (.data.repository.defaultBranchRef.target | type) == "object"
    and (.data.repository.pullRequests.nodes | type) == "array"
    and (.data.repository.refs.nodes | type) == "array")
  | .data.repository
  | { branch: (.defaultBranchRef.name | clean(40)),
      main: (.defaultBranchRef.target | checks),
      prs: ([ .pullRequests.nodes[]
              | { key: (.number | tostring),
                  value: ({ title: (.title | clean(60)), head: .headRefOid }
                          + (.commits.nodes[0].commit | checks)) } ] | from_entries),
      tags: [ .refs.nodes[].name | select(test("^v[0-9]+\\.[0-9]+\\.[0-9]+$")) ] }
'

# Compare a snapshot with what was last seen. $gone maps each pull request that left
# the open list to MERGED or CLOSED; one that isn't in it is kept and read again.
# shellcheck disable=SC2016 # the $names are jq variables
COMPARE='
  def version: ltrimstr("v") | split(".") | map(tonumber);
  def outcome: "\(.ci)" + (if .failed then " (\(.failed))" else "" end);
  # A check that is still running never replaces the last finished result of the
  # same commit; a new commit on a pull request starts with none.
  def keep($old): if .ci == null and $old.ci then . + {ci: $old.ci, failed: $old.failed} else . end;
  if $old == null then
      ($new.prs | to_entries | sort_by(-(.key | tonumber))) as $open
      | { lines: (
            [ "GitHub: \($open | length) open PRs, \($new.branch) CI \($new.main | if .ci then outcome else "pending" end), latest tag \($new.tags | sort_by(version) | last // "none")" ]
            + [ $open[:10][] | "PR #\(.key): CI \(.value | if .ci then outcome else "pending" end) (\(.value.title))" ]
            + [ if ($open | length) > 10 then "and \(($open | length) - 10) more open PRs" else empty end ] ),
          state: {main: $new.main, prs: $new.prs, tags: $new.tags} }
    else
      ($new.main | keep($old.main)) as $main
      | ($new.prs | with_entries(.key as $n
          | .value |= if .head == $old.prs[$n].head then keep($old.prs[$n]) else . end)) as $prs
      | ($old.prs | with_entries(select(.key as $n | ($prs | has($n) | not) and ($gone[$n] == null)))) as $unread
      | ($new.tags - $old.tags) as $tags
      | { lines: (
            [ if $main.ci != $old.main.ci then "\($new.branch) CI: \($main | outcome)" else empty end ]
            + [ $prs | to_entries | sort_by(.key | tonumber)[]
                | .key as $n | .value as $pr | $old.prs[$n] as $was
                | if $was == null then "PR #\($n): opened (\($pr.title))"
                  elif $was.head != $pr.head then "PR #\($n): new commits \($pr.head[0:7]) (\($pr.title))"
                  else empty end,
                  if $pr.ci and ($was.head != $pr.head or $pr.ci != $was.ci) then "PR #\($n) CI: \($pr | outcome)" else empty end ]
            + [ $gone | to_entries[] | "PR #\(.key): \(.value | ascii_downcase) (\($old.prs[.key].title))" ]
            + [ $tags | sort_by(version)[] | "release tag: \(.)" ] ),
          state: {main: $main, prs: ($prs + $unread), tags: ($old.tags + $tags)} }
    end
'

# What was last seen; null until the first good read.
old="null"

# Read GitHub once and print what changed. Fails, changing nothing, if the read
# fails or can't be parsed.
poll() {
  local raw new gone number status out
  raw="$(gh_read api graphql -F owner='{owner}' -F repo='{repo}' -f query="${QUERY}")" || return 1
  new="$(jq -ce "${NORMALISE}" <<<"${raw}" 2>/dev/null)" || return 1
  [[ -n "${new}" ]] || return 1

  gone="{}"
  for number in $(jq -r --argjson new "${new}" '.prs // {} | keys[] | select(. as $n | $new.prs | has($n) | not)' <<<"${old}"); do
    status="$(gh_read pr view "${number}" --json state --jq .state)" || continue
    case "${status}" in
      MERGED | CLOSED) gone="$(jq -c --arg n "${number}" --arg s "${status}" '.[$n] = $s' <<<"${gone}")" ;;
    esac
  done

  out="$(jq -cn --argjson old "${old}" --argjson new "${new}" --argjson gone "${gone}" "${COMPARE}" 2>/dev/null)" \
    || return 1
  while IFS= read -r line; do
    say "${line}"
  done < <(jq -r '.lines[]' <<<"${out}")
  old="$(jq -c '.state' <<<"${out}")"
}

failures=0
warned=0
worked=0
while kill -0 "${PARENT}" 2>/dev/null; do
  if poll; then
    [[ "${warned}" -eq 0 ]] || say "GitHub: reading again"
    failures=0
    warned=0
    worked=1
  else
    failures=$((failures + 1))
    # Say so at once if GitHub never worked, and otherwise only if it persists.
    if [[ "${warned}" -eq 0 ]] && { [[ "${worked}" -eq 0 ]] || [[ "${failures}" -ge "${WARN_AFTER}" ]]; }; then
      say "WARN: can't read GitHub (check that gh is logged in and online); still trying"
      warned=1
    fi
  fi
  sleep "${INTERVAL}"
done
