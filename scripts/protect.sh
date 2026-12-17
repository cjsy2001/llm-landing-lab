#!/usr/bin/env bash
# Branch and deploy protection (plan.md § CI/CD "Protection"; D-013, D-018). Run once by the
# owner with their own `gh` login, before the stage 2 pull request is merged.
#
#   scripts/protect.sh [--dry-run]
#
# It creates or updates:
#   - one repository ruleset on `main`: changes arrive through a pull request (0 approvals,
#     the owner is the only maintainer) and two status checks must pass, `ci-gate` (the last
#     job of ci.yml, which needs every other job) and `gitleaks` (the secrets workflow);
#   - the `azure-prod` environment, limited to deployments from `main`.
# Idempotent: a second run updates the same ruleset and adds nothing. A job added to ci.yml
# later is covered by `ci-gate`, so the script does not have to be run again.
#
# --dry-run prints the `gh api` calls and their payloads and makes no call.
#
# Payload fields: https://docs.github.com/en/rest/repos/rules,
# https://docs.github.com/en/rest/deployments/environments and
# https://docs.github.com/en/rest/deployments/branch-policies (verification.md, Values).
set -euo pipefail

REPO=cjsy2001/llm-landing-lab
BRANCH=main
RULESET_NAME=main-protection
ENVIRONMENT=azure-prod
API_VERSION=2026-03-10

DRY_RUN=0

die() {
  echo "protect: ERROR: $*" >&2
  exit 1
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --dry-run) DRY_RUN=1; shift ;;
    -h | --help) sed -n '2,5p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) die "unknown argument: $1 (see --help)" ;;
  esac
done

command -v jq >/dev/null 2>&1 || die "jq not found"
if [ "$DRY_RUN" -eq 0 ]; then
  command -v gh >/dev/null 2>&1 || die "gh not found"
fi

HEADERS=(-H "Accept: application/vnd.github+json" -H "X-GitHub-Api-Version: $API_VERSION")

# The check context of an Actions job without `name:` is its job id (A-028, verification.md).
RULESET=$(jq -n --arg name "$RULESET_NAME" --arg ref "refs/heads/$BRANCH" '{
  name: $name,
  target: "branch",
  enforcement: "active",
  conditions: {ref_name: {include: [$ref], exclude: []}},
  rules: [
    {
      type: "pull_request",
      parameters: {
        required_approving_review_count: 0,
        dismiss_stale_reviews_on_push: false,
        require_code_owner_review: false,
        require_last_push_approval: false,
        required_review_thread_resolution: false
      }
    },
    {
      type: "required_status_checks",
      parameters: {
        required_status_checks: [{context: "ci-gate"}, {context: "gitleaks"}],
        strict_required_status_checks_policy: false
      }
    }
  ]
}')
# Custom branch policies on, so that the list below (only `main`) decides what may deploy.
ENVIRONMENT_BODY=$(jq -n '{deployment_branch_policy: {protected_branches: false, custom_branch_policies: true}}')
POLICY_BODY=$(jq -n --arg name "$BRANCH" '{name: $name, type: "branch"}')

# call METHOD PATH [BODY]: print the call (and its payload); run it unless this is a dry run.
call() {
  local method=$1 path=$2 body=${3:-}
  if [ -n "$body" ]; then
    echo "gh api --method $method $path --input - <<'JSON'"
    echo "$body"
    echo "JSON"
  else
    echo "gh api --method $method $path"
  fi
  [ "$DRY_RUN" -eq 0 ] || return 0
  if [ -n "$body" ]; then
    gh api --method "$method" "${HEADERS[@]}" "$path" --input - <<<"$body" >/dev/null
  else
    gh api --method "$method" "${HEADERS[@]}" "$path" >/dev/null
  fi
}

echo "== ruleset $RULESET_NAME on $BRANCH"
if [ "$DRY_RUN" -eq 1 ]; then
  echo "gh api --method GET repos/$REPO/rulesets   # find a ruleset named $RULESET_NAME"
  echo "# not found: create it; found: PUT repos/$REPO/rulesets/<ruleset id> with the same payload"
  call POST "repos/$REPO/rulesets" "$RULESET"
else
  ruleset_id=$(gh api "${HEADERS[@]}" "repos/$REPO/rulesets" --jq ".[] | select(.name == \"$RULESET_NAME\") | .id" | head -n1)
  if [ -n "$ruleset_id" ]; then
    call PUT "repos/$REPO/rulesets/$ruleset_id" "$RULESET"
  else
    call POST "repos/$REPO/rulesets" "$RULESET"
  fi
fi

echo
echo "== environment $ENVIRONMENT: deployments from $BRANCH only"
call PUT "repos/$REPO/environments/$ENVIRONMENT" "$ENVIRONMENT_BODY"
POLICIES=repos/$REPO/environments/$ENVIRONMENT/deployment-branch-policies
if [ "$DRY_RUN" -eq 1 ]; then
  echo "gh api --method GET $POLICIES   # add the policy below unless it is already there"
  call POST "$POLICIES" "$POLICY_BODY"
  exit 0
fi

names=$(gh api "${HEADERS[@]}" "$POLICIES" --jq '.branch_policies[] | "\(.type // "branch"):\(.name)"')
if ! grep -qx "branch:$BRANCH" <<<"$names"; then
  call POST "$POLICIES" "$POLICY_BODY"
fi

# ---- read back -------------------------------------------------------------------------------
echo
echo "== check"
failed=0
contexts=$(gh api "${HEADERS[@]}" "repos/$REPO/rulesets" --jq ".[] | select(.name == \"$RULESET_NAME\") | .id" | head -n1 |
  xargs -I{} gh api "${HEADERS[@]}" "repos/$REPO/rulesets/{}" \
    --jq '[.rules[] | select(.type == "required_status_checks") | .parameters.required_status_checks[].context] | sort | join(",")')
if [ "$contexts" = "ci-gate,gitleaks" ]; then
  echo "   ok: required checks are ci-gate and gitleaks"
else
  echo "   FAIL: required checks are '$contexts'" >&2
  failed=1
fi
others=$(gh api "${HEADERS[@]}" "$POLICIES" --jq '.branch_policies[] | "\(.type // "branch"):\(.name)"' | grep -vx "branch:$BRANCH" || true)
if [ -z "$others" ]; then
  echo "   ok: $ENVIRONMENT deploys from $BRANCH only"
else
  echo "   FAIL: $ENVIRONMENT also allows: $others (remove them in Settings > Environments)" >&2
  failed=1
fi
[ "$failed" -eq 0 ] || die "protection is not as intended"
echo "protect: ok"
