#!/usr/bin/env bash
# Destroy everything spec 001 created in Azure (plan.md § Azure resources "Teardown"; D-017).
# Run by the owner with their own `az login`; the purge needs a right that no identity of this
# project holds.
#
#   scripts/teardown.sh [--dry-run] [--yes]
#
# A bare `az group delete` is not enough: a deleted Azure OpenAI account keeps its name for 48
# hours unless it is purged, and a soft-deleted Log Analytics workspace keeps its name for 14
# days, so the next deploy would fail. Hence five steps, in this order:
#   1. delete the Log Analytics workspace permanently (releases its name);
#   2. delete and purge the Azure OpenAI account;
#   3. delete the resource group (this also removes the Terraform state);
#   4. delete the `llmlab-api` app registration;
#   5. check that the group is gone and that no deleted `oai-llmlab-` account is left.
# Idempotent: a step whose resource is already gone is skipped.
#
# --dry-run makes no Azure call and needs neither a login nor `az`. It prints the commands of
# the five steps, with `oai-llmlab-<sfx>` and `<app id>` where a real run reads the name from
# Azure. --yes skips the confirmation question.
set -euo pipefail

RG=rg-stf-llm-landing-lab
LOCATION=eastus2
WORKSPACE=log-llmlab
ACCOUNT_PREFIX=oai-llmlab-
API_APP_NAME=llmlab-api

DRY_RUN=0
ASSUME_YES=0

die() {
  echo "teardown: ERROR: $*" >&2
  exit 1
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --dry-run) DRY_RUN=1; shift ;;
    --yes) ASSUME_YES=1; shift ;;
    -h | --help) sed -n '2,6p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) die "unknown argument: $1 (see --help)" ;;
  esac
done

quote() {
  if [[ $1 =~ ^[A-Za-z0-9_./:=@%+,\<\>-]+$ ]]; then
    printf '%s' "$1"
  else
    printf "'%s'" "${1//\'/\'\\\'\'}"
  fi
}

show() {
  local arg
  printf 'az'
  for arg in "$@"; do
    printf ' '
    quote "$arg"
  done
  printf '\n'
}

# run ARGS...: print the command; run it unless this is a dry run.
run() {
  show "$@"
  [ "$DRY_RUN" -eq 1 ] || az "$@" --only-show-errors --output none
}

# read_tsv ARGS...: a read that a real run needs to decide what to do. Never called in a dry run.
read_tsv() {
  az "$@" --only-show-errors --output tsv
}

say() {
  printf '\n== %s\n' "$*"
}

DELETED_QUERY="[?starts_with(name, '$ACCOUNT_PREFIX')].[name, id]"

if [ "$DRY_RUN" -eq 1 ]; then
  say "dry run: no Azure call is made; names read from Azure appear as placeholders"
  say "1/5 delete the Log Analytics workspace permanently"
  run monitor log-analytics workspace delete --resource-group "$RG" --workspace-name "$WORKSPACE" --force true --yes
  say "2/5 delete and purge the Azure OpenAI account"
  run cognitiveservices account list --resource-group "$RG" --query "[?starts_with(name, '$ACCOUNT_PREFIX')].name"
  run cognitiveservices account delete --resource-group "$RG" --name "${ACCOUNT_PREFIX}<sfx>"
  run cognitiveservices account purge --location "$LOCATION" --resource-group "$RG" --name "${ACCOUNT_PREFIX}<sfx>"
  say "3/5 delete the resource group"
  run group delete --name "$RG" --yes
  say "4/5 delete the app registration $API_APP_NAME"
  run ad app delete --id "<app id>"
  say "5/5 checks"
  run group exists --name "$RG"
  run cognitiveservices account list-deleted --query "$DELETED_QUERY"
  exit 0
fi

command -v az >/dev/null 2>&1 || die "az not found"
SUBSCRIPTION=$(read_tsv account show --query "[name, id]" | tr '\n\t' '  ') || die "not logged in: run 'az login' first"

if [ "$ASSUME_YES" -eq 0 ]; then
  echo "This permanently deletes the resource group $RG, purges its Azure OpenAI account and"
  echo "deletes the app registration $API_APP_NAME, in subscription: $SUBSCRIPTION"
  printf 'Type the resource group name to continue: '
  read -r answer
  [ "$answer" = "$RG" ] || die "not confirmed; nothing was deleted"
fi

GROUP_EXISTS=$(read_tsv group exists --name "$RG")

say "1/5 delete the Log Analytics workspace permanently"
if [ "$GROUP_EXISTS" = "true" ] && [ -n "$(read_tsv monitor log-analytics workspace list --resource-group "$RG" --query "[?name=='$WORKSPACE'].name | [0]")" ]; then
  run monitor log-analytics workspace delete --resource-group "$RG" --workspace-name "$WORKSPACE" --force true --yes
else
  echo "   $WORKSPACE not found: skipped"
fi

say "2/5 delete and purge the Azure OpenAI account"
if [ "$GROUP_EXISTS" = "true" ]; then
  accounts=$(read_tsv cognitiveservices account list --resource-group "$RG" --query "[?starts_with(name, '$ACCOUNT_PREFIX')].name")
  for account in $accounts; do
    run cognitiveservices account delete --resource-group "$RG" --name "$account"
  done
  [ -n "$accounts" ] || echo "   no ${ACCOUNT_PREFIX}* account in $RG: nothing to delete"
fi
# Purge every deleted account of this resource group, including one left by an earlier run.
purged=0
while IFS=$'\t' read -r name id; do
  [ -n "$name" ] || continue
  case "${id,,}" in
    */resourcegroups/"${RG,,}"/*)
      run cognitiveservices account purge --location "$LOCATION" --resource-group "$RG" --name "$name"
      purged=$((purged + 1))
      ;;
  esac
done < <(read_tsv cognitiveservices account list-deleted --query "$DELETED_QUERY")
[ "$purged" -gt 0 ] || echo "   no deleted ${ACCOUNT_PREFIX}* account of $RG: nothing to purge"

say "3/5 delete the resource group"
if [ "$GROUP_EXISTS" = "true" ]; then
  run group delete --name "$RG" --yes
else
  echo "   $RG not found: skipped"
fi

say "4/5 delete the app registration $API_APP_NAME"
app_ids=$(read_tsv ad app list --filter "displayName eq '$API_APP_NAME'" --query "[].appId")
for app_id in $app_ids; do
  run ad app delete --id "$app_id"
done
[ -n "$app_ids" ] || echo "   $API_APP_NAME not found: skipped"

say "5/5 checks"
failed=0
show group exists --name "$RG"
if [ "$(read_tsv group exists --name "$RG")" = "false" ]; then
  echo "   ok: $RG does not exist"
else
  echo "   FAIL: $RG still exists" >&2
  failed=1
fi
show cognitiveservices account list-deleted --query "$DELETED_QUERY"
left=$(read_tsv cognitiveservices account list-deleted --query "$DELETED_QUERY" | awk -F'\t' -v rg="/resourcegroups/${RG,,}/" 'index(tolower($2), rg) {print $1}')
if [ -z "$left" ]; then
  echo "   ok: no deleted ${ACCOUNT_PREFIX}* account of $RG is left"
else
  echo "   FAIL: still soft-deleted (the name is blocked for 48 hours): $left" >&2
  failed=1
fi
[ "$failed" -eq 0 ] || die "teardown is not complete"
echo
echo "teardown: ok. To deploy again: scripts/bootstrap.sh, set the new secret values, make deploy."
