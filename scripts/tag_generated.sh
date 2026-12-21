#!/usr/bin/env bash
# Tags the alert rule that Application Insights generates ("Failure Anomalies - <component>").
# Azure creates it some minutes after the component, outside Terraform and without tags, and
# links it to an action group that may live in another resource group. Terraform cannot disable
# or manage it there: the deploy identity gets 403 LinkedAuthorizationFailed on that action
# group. Writing tags goes through Microsoft.Resources/tags and does not touch the link, so the
# rule gets the resource group's own tags and SC-008 holds.
#
#   scripts/tag_generated.sh          needs `az` (logged in); idempotent
set -euo pipefail

RG=${RESOURCE_GROUP:-rg-stf-llm-landing-lab}
RULE_TYPE=microsoft.alertsmanagement/smartDetectorAlertRules

for tool in az jq; do
  command -v "$tool" >/dev/null 2>&1 || { echo "tag_generated: ERROR: $tool not found" >&2; exit 2; }
done

mapfile -t TAGS < <(az group show --name "$RG" --query "tags" --output json |
  jq -r 'to_entries[] | "\(.key)=\(.value)"')
[ "${#TAGS[@]}" -gt 0 ] || { echo "tag_generated: ERROR: $RG has no tags to copy" >&2; exit 1; }

ids=$(az resource list --resource-group "$RG" --resource-type "$RULE_TYPE" \
  --query "[?tags.project==null || tags.spec==null || tags.owner==null || tags.product_line==null || tags.environment==null].id" \
  --output tsv)
if [ -z "$ids" ]; then
  echo "tag_generated: ok: no untagged generated alert rule in $RG"
  exit 0
fi
while IFS= read -r id; do
  [ -n "$id" ] || continue
  az tag update --resource-id "$id" --operation Merge --tags "${TAGS[@]}" --only-show-errors --output none
  echo "tag_generated: tagged ${id##*/}"
done <<<"$ids"
