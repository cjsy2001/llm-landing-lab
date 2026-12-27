#!/usr/bin/env bash
# Smoke check of the deployed app (plan.md § CI/CD, job `app`; SC-006, SC-008). It runs in the
# deploy workflow after `terraform apply`, as the deploy identity, and can be run by the owner
# after `az login`. Needs az, curl and jq, and the API app client id:
#
#   API_APP_CLIENT_ID=<llmlab-api client id> scripts/smoke.sh
#
# Checks, in this order (the first failure stops the script):
#   1. GET /healthz is 200 and reports "env":"azure" and "provider":"azure";
#   2. POST /v1/ask without a token is 401 (SC-006);
#   3. GET / without a token is 200 and carries the page's content security policy with
#      `frame-ancestors 'none'` (spec 003: the page's files are excluded from the built-in auth);
#   4. GET /v1/session without a token is 401 (spec 003: nothing else was excluded);
#   5. POST /v1/ask with a token answers the canonical question with at least one citation;
#   6. GET /openapi.json with a token is 404 (the docs are off when ENV=azure);
#   7. every resource in the resource group carries the tags project, spec, owner, product_line and environment (SC-008);
#   8. every role assignment of id-llmlab-app and id-llmlab-deploy has a scope inside the group.
set -euo pipefail

RG=rg-stf-llm-landing-lab
APP=ca-llmlab-api
QUESTION='How many days of parental leave do I get?'

fail() {
  echo "smoke: FAIL: $*" >&2
  exit 1
}

for tool in az curl jq; do
  command -v "$tool" >/dev/null 2>&1 || fail "missing tool: $tool"
done
[ -n "${API_APP_CLIENT_ID:-}" ] || fail "API_APP_CLIENT_ID is not set"

TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
BODY=$TMP/body.json
HEADERS=$TMP/headers.txt

FQDN=$(az resource show --resource-group "$RG" --name "$APP" --resource-type Microsoft.App/containerApps \
  --query properties.configuration.ingress.fqdn --output tsv) || fail "cannot read the container app $APP"
[ -n "$FQDN" ] || fail "the container app $APP has no ingress host name"
BASE=https://$FQDN
echo "smoke: $BASE"

# http METHOD PATH [curl arguments]: write the body to $BODY and the response headers to
# $HEADERS, and print the status code.
http() {
  local method=$1 path=$2
  shift 2
  curl --silent --output "$BODY" --dump-header "$HEADERS" --write-out '%{http_code}' --max-time 60 --request "$method" "$@" "$BASE$path" || true
}

# ---- 1. healthz (the app scales from zero, and a new role assignment can take minutes) ----
code=""
for _ in $(seq 1 30); do
  code=$(http GET /healthz)
  [ "$code" = "200" ] && break
  sleep 10
done
[ "$code" = "200" ] || fail "/healthz returned HTTP $code after 5 minutes: $(head -c 300 "$BODY" 2>/dev/null)"
jq -e '.env == "azure" and .provider == "azure"' "$BODY" >/dev/null ||
  fail "/healthz does not report env=azure and provider=azure: $(cat "$BODY")"
echo "smoke: ok 1/8 /healthz 200, env=azure, provider=azure, $(jq -r '.index_chunks' "$BODY") chunks"

ASK=(--header 'Content-Type: application/json' --data "$(jq -cn --arg q "$QUESTION" '{question: $q}')")

# ---- 2. no token: 401 (SC-006) ----
code=$(http POST /v1/ask "${ASK[@]}")
[ "$code" = "401" ] || fail "POST /v1/ask without a token returned HTTP $code, expected 401"
echo "smoke: ok 2/8 unauthenticated /v1/ask is 401"

# ---- 3. the page without a token: 200 with its content security policy (spec 003) ----
code=$(http GET /)
[ "$code" = "200" ] || fail "GET / without a token returned HTTP $code, expected 200 (is the path excluded from the built-in auth?)"
policy=$(grep -i '^content-security-policy:' "$HEADERS" | tr -d '\r' || true)
[ -n "$policy" ] || fail "GET / carries no Content-Security-Policy header"
case "$policy" in
  *"frame-ancestors 'none'"*) ;;
  *) fail "the content security policy of GET / does not forbid framing: $policy" ;;
esac
case "$policy" in
  *unsafe-inline* | *unsafe-eval*) fail "the content security policy of GET / allows inline or evaluated script: $policy" ;;
esac
echo "smoke: ok 3/8 the page is 200 without a token and carries its content security policy"

# ---- 4. the session route without a token: 401 (spec 003) ----
code=$(http GET /v1/session)
[ "$code" = "401" ] || fail "GET /v1/session without a token returned HTTP $code, expected 401"
echo "smoke: ok 4/8 unauthenticated /v1/session is 401"

# ---- 5. with a token: an answer with a citation (A-019) ----
TOKEN=$(az account get-access-token --resource "api://$API_APP_CLIENT_ID" --query accessToken --output tsv) ||
  fail "cannot get a token for api://<app client id>"
AUTH=(--header "Authorization: Bearer $TOKEN")
code=$(http POST /v1/ask "${AUTH[@]}" "${ASK[@]}")
[ "$code" = "200" ] || fail "POST /v1/ask with a token returned HTTP $code: $(head -c 300 "$BODY")"
jq -e '(.refused | not) and (.citations | length >= 1)' "$BODY" >/dev/null ||
  fail "the answer was refused or has no citation: $(head -c 300 "$BODY")"
echo "smoke: ok 5/8 authenticated /v1/ask is 200 with $(jq '.citations | length' "$BODY") citations"

# ---- 6. the docs are off ----
code=$(http GET /openapi.json "${AUTH[@]}")
[ "$code" = "404" ] || fail "GET /openapi.json with a token returned HTTP $code, expected 404"
echo "smoke: ok 6/8 authenticated /openapi.json is 404"

# ---- 7. tags (SC-008) ----
untagged=$(az resource list --resource-group "$RG" \
  --query "[?tags.project==null || tags.spec==null || tags.owner==null || tags.product_line==null || tags.environment==null].[type, name]" --output tsv) ||
  fail "cannot list the resources of $RG"
[ -z "$untagged" ] || fail "resources without the five tags: $(tr '\n\t' '; ' <<<"$untagged")"
echo "smoke: ok 7/8 all $(az resource list --resource-group "$RG" --query 'length(@)' --output tsv) resources carry project, spec, owner, product_line and environment"

# ---- 8. role scopes ----
RG_ID=$(az group show --name "$RG" --query id --output tsv)
for identity in id-llmlab-app id-llmlab-deploy; do
  principal=$(az identity show --resource-group "$RG" --name "$identity" --query principalId --output tsv) ||
    fail "cannot read the identity $identity"
  # The whole subscription if the caller may list it; otherwise the group and what it inherits
  # from above, which still shows an assignment at subscription or management-group scope.
  if scopes=$(az role assignment list --assignee-object-id "$principal" --all --query "[].scope" --output tsv 2>/dev/null); then
    how="whole subscription"
  else
    scopes=$(az role assignment list --assignee-object-id "$principal" --scope "$RG_ID" --include-inherited \
      --query "[].scope" --output tsv) || fail "cannot list the role assignments of $identity"
    how="resource group and inherited"
  fi
  [ -n "$scopes" ] || fail "$identity has no role assignment that this login can see"
  while IFS= read -r scope; do
    case "${scope,,}" in
      "${RG_ID,,}" | "${RG_ID,,}"/*) ;;
      *) fail "$identity has a role assignment outside $RG: $scope" ;;
    esac
  done <<<"$scopes"
  echo "smoke: ok 8/8 $identity: $(wc -l <<<"$scopes") role assignments, all inside $RG ($how)"
done

echo "smoke: ok"
