#!/usr/bin/env bash
# SC-007: on `main`, the latest run of ci.yml and of secrets.yml concluded `success` and none of
# its jobs was skipped (a skipped job counts as passed for a required check, so it is looked for
# on purpose). Needs `gh` (logged in) and `jq`.
#
#   scripts/check_ci.sh
set -euo pipefail

REPO=cjsy2001/llm-landing-lab
BRANCH=main

for tool in gh jq; do
  command -v "$tool" >/dev/null 2>&1 || { echo "check_ci: ERROR: $tool not found" >&2; exit 2; }
done

failed=0
# The REST API is used on purpose: `gh run list --branch` and `gh run view --json` do not exist in
# older gh releases (2.4.0 has neither), `gh api` does.
for workflow in ci.yml secrets.yml; do
  run=$(gh api "repos/$REPO/actions/workflows/$workflow/runs?branch=$BRANCH&per_page=1") ||
    { echo "check_ci: ERROR: listing the runs of $workflow failed" >&2; exit 2; }
  if [ "$(jq '.workflow_runs | length' <<<"$run")" -eq 0 ]; then
    echo "check_ci: FAIL: $workflow has no run on $BRANCH" >&2
    failed=1
    continue
  fi
  id=$(jq -r '.workflow_runs[0].id' <<<"$run")
  status=$(jq -r '.workflow_runs[0].status' <<<"$run")
  conclusion=$(jq -r '.workflow_runs[0].conclusion' <<<"$run")
  sha=$(jq -r '.workflow_runs[0].head_sha[0:7]' <<<"$run")
  if [ "$status" != "completed" ] || [ "$conclusion" != "success" ]; then
    echo "check_ci: FAIL: $workflow run $id ($sha) is $status/$conclusion: $(jq -r '.workflow_runs[0].html_url' <<<"$run")" >&2
    failed=1
    continue
  fi
  jobs=$(gh api "repos/$REPO/actions/runs/$id/jobs?per_page=100") ||
    { echo "check_ci: ERROR: listing the jobs of run $id failed" >&2; exit 2; }
  if [ "$(jq '.jobs | length' <<<"$jobs")" -eq 0 ]; then
    echo "check_ci: FAIL: $workflow run $id ($sha) lists no jobs" >&2
    failed=1
    continue
  fi
  not_success=$(jq -r '.jobs[] | select(.conclusion != "success") | "\(.name)=\(.conclusion)"' <<<"$jobs")
  if [ -n "$not_success" ]; then
    echo "check_ci: FAIL: $workflow run $id ($sha) has jobs that did not succeed: $(tr '\n' ' ' <<<"$not_success")" >&2
    failed=1
    continue
  fi
  echo "check_ci: ok: $workflow run $id ($sha): success, $(jq '.jobs | length' <<<"$jobs") jobs, none skipped"
done

[ "$failed" -eq 0 ] || exit 1
