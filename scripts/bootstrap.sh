#!/usr/bin/env bash
# One-time Azure setup for spec 001 (plan.md § Azure resources "Bootstrap"; research.md R-15, R-18).
# Run by the owner after `az login`, in the subscription that will hold the lab. Idempotent: a
# second run creates nothing new and prints the same values.
#
#   scripts/bootstrap.sh --alert-email <address> [--owner <alias>] [--no-budget]
#                        [--eval-principal <object id>] [--dry-run]
#                        [--product-line <value>] [--environment <value>]
#   ASK_UI_USERS="<object id> <object id>" scripts/bootstrap.sh ...   (optional, spec 003)
#
# It creates what Terraform cannot create for itself:
#   - the resource group, and the state storage account (shared-key access off) with the
#     `tfstate` container;
#   - the deploy identity `id-llmlab-deploy` with a GitHub federated credential for the
#     `azure-prod` environment, and its roles (all inside the resource group);
#   - a $10/month budget alert on the resource group, sent to --alert-email;
#   - the Entra app registration `llmlab-api` (the API audience) with the scope `ask`, the Azure
#     CLI pre-authorized, and its service principal;
#   - browser sign-in for the Ask UI (spec 003; research.md R-03, R-04 of that spec): ID-token
#     issuance and the web redirect URI of the deployed container app on that registration, the
#     default app role assigned to you, to the deploy identity and to each object id in
#     ASK_UI_USERS, and only then "assignment required" on the service principal, read back.
#     No client secret is created. This part prints placeholders in place of ids and the host
#     name, also in a real run. Run it after the app is deployed (D-048); before that it skips
#     the redirect URI with a notice.
# Then it prints the values of the GitHub secrets. Nothing it prints is ever committed.
#
# --dry-run prints every `az` command and runs none; values that a real run reads from Azure
# appear as placeholders (`<sfx>`, `<app client id>`, ...). It needs no login.
#
# Fallbacks (plan.md "Fallback switch"): the committed file infra/fallbacks.txt selects them
# (`a014`, `a018`). LLMLAB_FALLBACKS_FILE points at another file (tests).
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)

RG=rg-stf-llm-landing-lab
LOCATION=eastus2
REPO=cjsy2001/llm-landing-lab
GH_ENVIRONMENT=azure-prod
DEPLOY_IDENTITY=id-llmlab-deploy
APP_IDENTITY=id-llmlab-app
STATE_CONTAINER=tfstate
BUDGET_NAME=budget-llmlab
BUDGET_AMOUNT=10
BUDGET_API_VERSION=2026-06-01
API_APP_NAME=llmlab-api
API_SCOPE=ask
# Spec 003 (the Ask UI). The container app is created by infra/app, so it may not exist yet.
CONTAINER_APP=ca-llmlab-api
# "The default AppRole ID": assigned when the app defines no app role of its own
# (https://learn.microsoft.com/en-us/entra/identity/enterprise-apps/assign-user-or-group-access-portal).
DEFAULT_APP_ROLE_ID=00000000-0000-0000-0000-000000000000
GRAPH=https://graph.microsoft.com/v1.0
OPENAI_USER_ROLE="Cognitive Services OpenAI User"
# The Azure CLI's public client id (verification.md, Values, "Azure CLI public client id"):
# https://learn.microsoft.com/en-us/entra/identity/authentication/concept-mandatory-multifactor-authentication
AZURE_CLI_CLIENT_ID=04b07795-8ddb-461a-bbee-02f9e1bf7b46
FALLBACKS_FILE=${LLMLAB_FALLBACKS_FILE:-$ROOT/infra/fallbacks.txt}

DRY_RUN=0
NO_BUDGET=0
OWNER=cjsy2001
# Required by the subscription's tag policies (resource group creation is denied without them).
PRODUCT_LINE=central
ENVIRONMENT=development
ALERT_EMAIL=""
EVAL_PRINCIPAL=""

usage() {
  sed -n '2,9p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

die() {
  echo "bootstrap: ERROR: $*" >&2
  exit 1
}

need_value() {
  [ "$#" -ge 2 ] && [ -n "$2" ] || die "$1 needs a value"
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --alert-email) need_value "$@"; ALERT_EMAIL=$2; shift 2 ;;
    --owner) need_value "$@"; OWNER=$2; shift 2 ;;
    --product-line) need_value "$@"; PRODUCT_LINE=$2; shift 2 ;;
    --environment) need_value "$@"; ENVIRONMENT=$2; shift 2 ;;
    --eval-principal) need_value "$@"; EVAL_PRINCIPAL=$2; shift 2 ;;
    --no-budget) NO_BUDGET=1; shift ;;
    --dry-run) DRY_RUN=1; shift ;;
    -h | --help) usage; exit 0 ;;
    *) die "unknown argument: $1 (see --help)" ;;
  esac
done

if [ "$NO_BUDGET" -eq 0 ]; then
  [ -n "$ALERT_EMAIL" ] || die "--alert-email <address> is required (or pass --no-budget)"
  [[ $ALERT_EMAIL =~ ^[^@[:space:]]+@[^@[:space:]]+$ ]] || die "--alert-email is not an email address"
fi
[[ $OWNER =~ ^[A-Za-z0-9._-]+$ ]] || die "--owner may hold letters, digits, '.', '_' and '-' only"
[[ $PRODUCT_LINE =~ ^[A-Za-z0-9._-]+$ ]] || die "--product-line may hold letters, digits, '.', '_' and '-' only"
[[ $ENVIRONMENT =~ ^[A-Za-z0-9._-]+$ ]] || die "--environment may hold letters, digits, '.', '_' and '-' only"
if [ -n "$EVAL_PRINCIPAL" ]; then
  [[ $EVAL_PRINCIPAL =~ ^[0-9a-fA-F-]{36}$ ]] || die "--eval-principal must be an Entra object id (a GUID)"
fi
# Optional: the Entra object ids of the people who may sign in to the Ask UI, space-separated.
# From the environment only, so that no id is in a committed file or in the shell history of a
# shared machine as an argument.
read -r -a UI_USERS <<<"${ASK_UI_USERS:-}"
for user in ${UI_USERS[@]+"${UI_USERS[@]}"}; do
  [[ $user =~ ^[0-9a-fA-F-]{36}$ ]] || die "ASK_UI_USERS must hold Entra object ids (GUIDs) separated by spaces"
done

command -v jq >/dev/null 2>&1 || die "jq not found"
if [ "$DRY_RUN" -eq 0 ]; then
  command -v az >/dev/null 2>&1 || die "az not found"
  command -v curl >/dev/null 2>&1 || die "curl not found"
fi

# ---- fallbacks -------------------------------------------------------------------------------
FALLBACK_A014=0
FALLBACK_A018=0
[ -f "$FALLBACKS_FILE" ] || die "fallback file not found: $FALLBACKS_FILE"
while IFS= read -r line || [ -n "$line" ]; do
  value=${line%%#*}
  value=${value//[[:space:]]/}
  case "$value" in
    "") ;;
    a014) FALLBACK_A014=1 ;;
    a018) FALLBACK_A018=1 ;;
    *) die "$FALLBACKS_FILE: unknown fallback '$value' (known: a014, a018)" ;;
  esac
done <"$FALLBACKS_FILE"

# ---- running az ------------------------------------------------------------------------------
# Commands are echoed on fd 3 (the terminal), so a command substitution captures only the value.
exec 3>&1

quote() {
  if [[ $1 =~ ^[A-Za-z0-9_./:=@%+,\<\>-]+$ ]]; then
    printf '%s' "$1"
  else
    printf "'%s'" "${1//\'/\'\\\'\'}"
  fi
}

# mask VALUE NAME: from here on, `show` prints NAME in place of VALUE. The spec 003 step uses
# it so that a real run prints no object id and no host name.
MASK_VALUES=()
MASK_NAMES=()
mask() {
  [ -n "$1" ] || return 0
  MASK_VALUES+=("$1")
  MASK_NAMES+=("$2")
}

show() {
  local arg i
  printf 'az' >&3
  for arg in "$@"; do
    i=0
    while [ "$i" -lt "${#MASK_VALUES[@]}" ]; do
      arg=${arg//"${MASK_VALUES[$i]}"/${MASK_NAMES[$i]}}
      i=$((i + 1))
    done
    printf ' ' >&3
    quote "$arg" >&3
  done
  printf '\n' >&3
}

# az_do ARGS...: a command that changes something.
az_do() {
  show "$@"
  [ "$DRY_RUN" -eq 1 ] || az "$@" --only-show-errors --output none
}

# az_get PLACEHOLDER ARGS...: a command that reads one value (tsv). A dry run prints the
# command and returns the placeholder.
az_get() {
  local placeholder=$1
  shift
  show "$@"
  if [ "$DRY_RUN" -eq 1 ]; then
    printf '%s' "$placeholder"
  else
    az "$@" --only-show-errors --output tsv
  fi
}

say() {
  printf '\n== %s\n' "$*"
}

TAGS=(--tags "project=llm-landing-lab" "spec=001" "owner=$OWNER" "product_line=$PRODUCT_LINE" "environment=$ENVIRONMENT")

# assign PRINCIPAL_ID PRINCIPAL_TYPE ROLE SCOPE [extra `az role assignment create` arguments]
assign() {
  local principal=$1 type=$2 role=$3 scope=$4 existing
  shift 4
  existing=$(az_get "" role assignment list --assignee-object-id "$principal" --role "$role" --scope "$scope" --query "[0].id")
  if [ -n "$existing" ]; then
    echo "   already assigned: $role"
    return
  fi
  az_do role assignment create --assignee-object-id "$principal" --assignee-principal-type "$type" \
    --role "$role" --scope "$scope" "$@"
}

# identity NAME: create (or update the tags of) a user-assigned identity. Sets IDENTITY_PRINCIPAL
# and IDENTITY_CLIENT.
identity() {
  local name=$1
  az_do identity create --name "$name" --resource-group "$RG" --location "$LOCATION" "${TAGS[@]}"
  IDENTITY_PRINCIPAL=$(az_get "<$name principal id>" identity show --name "$name" --resource-group "$RG" --query principalId)
  IDENTITY_CLIENT=$(az_get "<$name client id>" identity show --name "$name" --resource-group "$RG" --query clientId)
}

# ---- 0. the subscription ---------------------------------------------------------------------
say "subscription"
SUBSCRIPTION_ID=$(az_get "<subscription id>" account show --query id)
TENANT_ID=$(az_get "<tenant id>" account show --query tenantId)
[ -n "$SUBSCRIPTION_ID" ] && [ -n "$TENANT_ID" ] || die "not logged in: run 'az login' first"
if [ "$DRY_RUN" -eq 0 ]; then
  echo "   using subscription $(az account show --query name --output tsv) ($SUBSCRIPTION_ID)"
fi
if [ "$FALLBACK_A014" -eq 1 ] || [ "$FALLBACK_A018" -eq 1 ]; then
  echo "   fallbacks from $FALLBACKS_FILE:$([ "$FALLBACK_A014" -eq 1 ] && printf ' a014')$([ "$FALLBACK_A018" -eq 1 ] && printf ' a018')"
fi

# ---- 0b. resource providers ------------------------------------------------------------------
# The deploy identity is Contributor on the resource group only, so it cannot register a
# resource provider (a subscription-level action); infra/ sets
# `resource_provider_registrations = "none"`. The owner registers them here, once.
say "resource providers"
PROVIDERS=(Microsoft.Storage Microsoft.ManagedIdentity Microsoft.CognitiveServices
  Microsoft.OperationalInsights Microsoft.Insights Microsoft.App)
[ "$FALLBACK_A014" -eq 0 ] || PROVIDERS+=(Microsoft.ContainerRegistry)
for namespace in "${PROVIDERS[@]}"; do
  az_do provider register --namespace "$namespace" --wait
done

# ---- 1. resource group -----------------------------------------------------------------------
say "resource group $RG"
az_do group create --name "$RG" --location "$LOCATION" "${TAGS[@]}"
RG_ID=$(az_get "/subscriptions/<subscription id>/resourceGroups/$RG" group show --name "$RG" --query id)
# <sfx> = substr(sha1(<resource group id>), 0, 6), the same expression as in infra/ (R-10).
if [ "$DRY_RUN" -eq 1 ]; then
  SFX="<sfx>"
else
  SFX=$(printf '%s' "$RG_ID" | sha1sum | cut -c1-6)
fi

# ---- 2. Terraform state storage --------------------------------------------------------------
STORAGE=stllmlabtf$SFX
STORAGE_ID=$RG_ID/providers/Microsoft.Storage/storageAccounts/$STORAGE
say "state storage $STORAGE"
storage_create() {
  az_do storage account create --name "$STORAGE" --resource-group "$RG" --location "$LOCATION" \
    --sku Standard_LRS --kind StorageV2 --allow-shared-key-access false \
    --allow-blob-public-access false --min-tls-version TLS1_2 --https-only true "${TAGS[@]}"
}
# After a teardown the name may not be free at once (A-027): retry for up to 10 minutes.
attempt=1
until storage_create; do
  [ "$attempt" -lt 20 ] || die "could not create the storage account $STORAGE after 10 minutes"
  echo "   create failed (attempt $attempt of 20); retrying in 30 seconds"
  attempt=$((attempt + 1))
  sleep 30
done
# The management-plane command: it needs no data-plane role and no account key.
az_do storage container-rm create --name "$STATE_CONTAINER" --storage-account "$STORAGE" --resource-group "$RG"

# ---- 3. deploy identity, federated credential, roles -----------------------------------------
say "deploy identity $DEPLOY_IDENTITY"
identity "$DEPLOY_IDENTITY"
DEPLOY_PRINCIPAL=$IDENTITY_PRINCIPAL
DEPLOY_CLIENT=$IDENTITY_CLIENT
# A repository created after 2026-07-15 presents an immutable subject that carries the owner id
# and the repository id: repo:OWNER@<owner id>/REPO@<repo id>:environment:NAME
# (https://docs.github.com/en/actions/reference/security/oidc, "Immutable subject claims").
# The old form without ids gets AADSTS700213 at azure/login. The ids are public and are read
# from the GitHub API; `create` replaces a credential of the same name, so a re-run fixes an old one.
if [ "$DRY_RUN" -eq 1 ]; then
  SUBJECT_REPO="${REPO%%/*}@<owner id>/${REPO##*/}@<repo id>"
else
  SUBJECT_REPO=$(curl -fsS "https://api.github.com/repos/$REPO" |
    jq -er '"\(.owner.login)@\(.owner.id)/\(.name)@\(.id)"') ||
    die "cannot read the owner id and repository id of $REPO from the GitHub API"
fi
az_do identity federated-credential create --name "github-$GH_ENVIRONMENT" \
  --identity-name "$DEPLOY_IDENTITY" --resource-group "$RG" \
  --issuer https://token.actions.githubusercontent.com \
  --subject "repo:$SUBJECT_REPO:environment:$GH_ENVIRONMENT" --audiences api://AzureADTokenExchange

assign "$DEPLOY_PRINCIPAL" ServicePrincipal Contributor "$RG_ID"
assign "$DEPLOY_PRINCIPAL" ServicePrincipal "Storage Blob Data Contributor" \
  "$STORAGE_ID/blobServices/default/containers/$STATE_CONTAINER"

if [ "$FALLBACK_A018" -eq 0 ]; then
  # Role Based Access Control Administrator, constrained so that the deploy identity can assign
  # and remove one role only (A-018; the "Constrain roles" example of
  # https://learn.microsoft.com/en-us/azure/role-based-access-control/delegate-role-assignments-examples).
  OPENAI_USER_ROLE_ID=$(az_get "<role definition id>" role definition list --name "$OPENAI_USER_ROLE" --query "[0].name")
  [ -n "$OPENAI_USER_ROLE_ID" ] || die "role definition not found: $OPENAI_USER_ROLE"
  CONDITION="((!(ActionMatches{'Microsoft.Authorization/roleAssignments/write'})) OR (@Request[Microsoft.Authorization/roleAssignments:RoleDefinitionId] ForAnyOfAnyValues:GuidEquals {$OPENAI_USER_ROLE_ID})) AND ((!(ActionMatches{'Microsoft.Authorization/roleAssignments/delete'})) OR (@Resource[Microsoft.Authorization/roleAssignments:RoleDefinitionId] ForAnyOfAnyValues:GuidEquals {$OPENAI_USER_ROLE_ID}))"
  assign "$DEPLOY_PRINCIPAL" ServicePrincipal "Role Based Access Control Administrator" "$RG_ID" \
    --condition "$CONDITION" --condition-version 2.0 \
    --description "may assign and remove $OPENAI_USER_ROLE only"
fi

# ---- 4. fallbacks ----------------------------------------------------------------------------
if [ "$FALLBACK_A014" -eq 1 ] || [ "$FALLBACK_A018" -eq 1 ]; then
  say "app identity $APP_IDENTITY (fallback: bootstrap creates it, infra/platform reads it)"
  identity "$APP_IDENTITY"
  APP_PRINCIPAL=$IDENTITY_PRINCIPAL
fi

if [ "$FALLBACK_A018" -eq 1 ]; then
  say "fallback a018: $OPENAI_USER_ROLE at resource-group scope, assigned here"
  assign "$APP_PRINCIPAL" ServicePrincipal "$OPENAI_USER_ROLE" "$RG_ID"
  assign "$DEPLOY_PRINCIPAL" ServicePrincipal "$OPENAI_USER_ROLE" "$RG_ID"
  if [ -n "$EVAL_PRINCIPAL" ]; then
    assign "$EVAL_PRINCIPAL" User "$OPENAI_USER_ROLE" "$RG_ID"
  fi
fi

if [ "$FALLBACK_A014" -eq 1 ]; then
  REGISTRY=crllmlab$SFX
  REGISTRY_ID=$RG_ID/providers/Microsoft.ContainerRegistry/registries/$REGISTRY
  say "fallback a014: container registry $REGISTRY"
  az_do acr create --name "$REGISTRY" --resource-group "$RG" --location "$LOCATION" --sku Basic \
    --admin-enabled false "${TAGS[@]}"
  assign "$APP_PRINCIPAL" ServicePrincipal AcrPull "$REGISTRY_ID"
  assign "$DEPLOY_PRINCIPAL" ServicePrincipal AcrPush "$REGISTRY_ID"
fi

# ---- 5. budget alert -------------------------------------------------------------------------
if [ "$NO_BUDGET" -eq 1 ]; then
  say "budget: skipped (--no-budget)"
else
  say "budget $BUDGET_NAME: \$$BUDGET_AMOUNT a month on $RG"
  BUDGETS_URL=https://management.azure.com$RG_ID/providers/Microsoft.Consumption/budgets
  # A budget's start date cannot change once it exists, so a second run keeps the first one.
  BUDGET_START=$(az_get "" rest --method get --url "$BUDGETS_URL?api-version=$BUDGET_API_VERSION" \
    --query "value[?name=='$BUDGET_NAME'].properties.timePeriod.startDate | [0]")
  [ -n "$BUDGET_START" ] || BUDGET_START=$(date -u +%Y-%m-01T00:00:00Z)
  BUDGET_END=$((${BUDGET_START:0:4} + 10))${BUDGET_START:4}
  # `az consumption budget create` has no notification option; the REST API takes contact emails (A-033).
  BUDGET_BODY=$(jq -cn --arg email "$ALERT_EMAIL" --arg from "$BUDGET_START" --arg until "$BUDGET_END" \
    --argjson amount "$BUDGET_AMOUNT" '{
      properties: {
        category: "Cost",
        amount: $amount,
        timeGrain: "Monthly",
        timePeriod: {startDate: $from, endDate: $until},
        notifications: {
          actual_over_80_percent: {enabled: true, operator: "GreaterThan", threshold: 80, thresholdType: "Actual", contactEmails: [$email]},
          actual_over_100_percent: {enabled: true, operator: "GreaterThan", threshold: 100, thresholdType: "Actual", contactEmails: [$email]}
        }
      }
    }')
  az_do rest --method put --url "$BUDGETS_URL/$BUDGET_NAME?api-version=$BUDGET_API_VERSION" \
    --headers Content-Type=application/json --body "$BUDGET_BODY"
fi

# ---- 6. the API app registration -------------------------------------------------------------
say "Entra app registration $API_APP_NAME"
API_APP_ID=$(az_get "" ad app list --filter "displayName eq '$API_APP_NAME'" --query "[0].appId")
if [ -z "$API_APP_ID" ]; then
  API_APP_ID=$(az_get "<app client id>" ad app create --display-name "$API_APP_NAME" --sign-in-audience AzureADMyOrg --query appId)
fi
[ -n "$API_APP_ID" ] || die "could not create or find the app registration $API_APP_NAME"
# A-024: api://<app client id> is the default identifier URI format.
az_do ad app update --id "$API_APP_ID" --identifier-uris "api://$API_APP_ID"

SCOPE_ID=$(az_get "" ad app show --id "$API_APP_ID" --query "api.oauth2PermissionScopes[?value=='$API_SCOPE'].id | [0]")
if [ -z "$SCOPE_ID" ]; then
  if [ "$DRY_RUN" -eq 1 ]; then
    SCOPE_ID="<scope id>"
  else
    SCOPE_ID=$(cat /proc/sys/kernel/random/uuid 2>/dev/null || uuidgen) || die "cannot generate a GUID"
  fi
fi
GRAPH_APP_URL="https://graph.microsoft.com/v1.0/applications(appId='$API_APP_ID')"
SCOPE_BODY=$(jq -cn --arg id "$SCOPE_ID" --arg value "$API_SCOPE" '{
  api: {oauth2PermissionScopes: [{
    id: $id, value: $value, type: "User", isEnabled: true,
    adminConsentDisplayName: "Ask the HR assistant",
    adminConsentDescription: "Allows the app to ask the HR assistant questions as the signed-in user.",
    userConsentDisplayName: "Ask the HR assistant",
    userConsentDescription: "Allows the app to ask the HR assistant questions for you."
  }]}
}')
az_do rest --method patch --url "$GRAPH_APP_URL" --headers Content-Type=application/json --body "$SCOPE_BODY"
# A second request: a scope cannot be pre-authorized in the request that creates it. With the
# Azure CLI pre-authorized, `az account get-access-token --resource api://<app client id>` works
# for a signed-in user without a consent prompt (A-020).
PREAUTH_BODY=$(jq -cn --arg cli "$AZURE_CLI_CLIENT_ID" --arg id "$SCOPE_ID" \
  '{api: {preAuthorizedApplications: [{appId: $cli, delegatedPermissionIds: [$id]}]}}')
az_do rest --method patch --url "$GRAPH_APP_URL" --headers Content-Type=application/json --body "$PREAUTH_BODY"

# A-032: an app created through the API has no service principal until one is created.
API_SP=$(az_get "" ad sp list --filter "appId eq '$API_APP_ID'" --query "[0].id")
if [ -z "$API_SP" ]; then
  az_do ad sp create --id "$API_APP_ID"
else
  echo "   service principal already exists"
fi

# ---- 6b. browser sign-in and assigned users (spec 003) ----------------------------------------
# Sign-in for the Ask UI uses the built-in authentication of the container app without a client
# secret (D-040), limited to users assigned to the application (D-041). The order matters
# (D-046): the existing callers are assigned first, and "assignment required" is switched on
# only after every assignment succeeded (`set -e` stops the script before it otherwise).
say "browser sign-in and assigned users (spec 003)"
mask "$API_APP_ID" "<app client id>"
API_SP=$(az_get "<api service principal id>" ad sp show --id "$API_APP_ID" --query id)
[ -n "$API_SP" ] || die "the service principal of $API_APP_NAME was not found"
mask "$API_SP" "<api service principal id>"

# The redirect URI needs the host name of the deployed app. It is read here, used once and
# neither printed nor written to a file.
APP_EXISTS=$(az_get "<container app id>" resource list --resource-group "$RG" --name "$CONTAINER_APP" \
  --resource-type Microsoft.App/containerApps --query "[0].name")
APP_HOST=""
if [ -n "$APP_EXISTS" ]; then
  APP_HOST=$(az_get "<container app host>" resource show --resource-group "$RG" --name "$CONTAINER_APP" \
    --resource-type Microsoft.App/containerApps --query properties.configuration.ingress.fqdn)
fi
if [ -n "$APP_HOST" ]; then
  mask "$APP_HOST" "<container app host>"
  # `--web-redirect-uris` replaces the list: the registration has this one redirect URI.
  az_do ad app update --id "$API_APP_ID" --enable-id-token-issuance true \
    --web-redirect-uris "https://$APP_HOST/.auth/login/aad/callback"
else
  echo "   NOTICE: $CONTAINER_APP is not deployed yet, so the redirect URI is not set."
  echo "           Run this script again after the first deploy; sign-in fails until then."
  az_do ad app update --id "$API_APP_ID" --enable-id-token-issuance true
fi

# assign_app_role PRINCIPAL_ID LABEL: give a user or service principal the default app role on
# the API's service principal, unless it has it already. The check reads the first page of
# assignments, which is enough for a lab with a handful of them; a missed one only means that
# the POST is tried again and Graph refuses the duplicate.
assign_app_role() {
  local principal=$1 label=$2 existing body
  existing=$(az_get "" rest --method get --url "$GRAPH/servicePrincipals/$API_SP/appRoleAssignedTo" \
    --query "value[?principalId=='$principal'] | [0].id")
  if [ -n "$existing" ]; then
    echo "   already assigned: $label"
    return
  fi
  body=$(jq -cn --arg principal "$principal" --arg resource "$API_SP" --arg role "$DEFAULT_APP_ROLE_ID" \
    '{principalId: $principal, resourceId: $resource, appRoleId: $role}')
  az_do rest --method post --url "$GRAPH/servicePrincipals/$API_SP/appRoleAssignedTo" \
    --headers Content-Type=application/json --body "$body"
  echo "   assigned: $label"
}

OWNER_OBJECT=$(az_get "<your object id>" ad signed-in-user show --query id)
[ -n "$OWNER_OBJECT" ] || die "cannot read the signed-in user (run this as a person, not as a service principal)"
mask "$OWNER_OBJECT" "<your object id>"
mask "$DEPLOY_PRINCIPAL" "<$DEPLOY_IDENTITY principal id>"
assign_app_role "$OWNER_OBJECT" "you (the signed-in user)"
assign_app_role "$DEPLOY_PRINCIPAL" "$DEPLOY_IDENTITY (the smoke check)"
n=0
for user in ${UI_USERS[@]+"${UI_USERS[@]}"}; do
  n=$((n + 1))
  mask "$user" "<ASK_UI_USERS $n>"
  assign_app_role "$user" "ASK_UI_USERS entry $n"
done

az_do ad sp update --id "$API_APP_ID" --set appRoleAssignmentRequired=true
ASSIGNMENT_REQUIRED=$(az_get "<read back in a real run>" ad sp show --id "$API_APP_ID" --query appRoleAssignmentRequired)
echo "   assignment required: $ASSIGNMENT_REQUIRED"
if [ "$DRY_RUN" -eq 0 ] && [ "$ASSIGNMENT_REQUIRED" != "true" ]; then
  die "appRoleAssignmentRequired did not read back as true"
fi
echo "   rollback (everyone in the tenant may sign in again):"
echo "     az ad sp update --id <app client id> --set appRoleAssignmentRequired=false"

# ---- 7. what to do next ----------------------------------------------------------------------
cat <<EOF

== done. Set these GitHub secrets on $REPO (Settings > Secrets and variables > Actions),
   or with: gh secret set <NAME> --repo $REPO --body <value>
   None of them is a credential, but none belongs in git (D-002).

AZURE_CLIENT_ID=$DEPLOY_CLIENT
AZURE_TENANT_ID=$TENANT_ID
AZURE_SUBSCRIPTION_ID=$SUBSCRIPTION_ID
API_APP_CLIENT_ID=$API_APP_ID
EOF
if [ -n "$EVAL_PRINCIPAL" ]; then
  echo "EVAL_PRINCIPAL_OBJECT_ID=$EVAL_PRINCIPAL"
else
  echo "(optional) EVAL_PRINCIPAL_OBJECT_ID=<your Entra object id>, to run 'make eval PROVIDER=azure' yourself:"
  echo "           az ad signed-in-user show --query id --output tsv"
fi
cat <<EOF

Terraform state: storage account $STORAGE, container $STATE_CONTAINER, in $RG.

Package visibility (A-022): the app pulls ghcr.io/$REPO without a credential, so the package must be
public. GitHub documents that a first publish is private, but in this lab's deploys the package was
public without any action. Only if the app job fails to pull the image, open
  https://github.com/users/${REPO%%/*}/packages/container/${REPO##*/}/settings
(for an organization: /orgs/ in place of /users/), Danger Zone > Change visibility, then re-run the
app job. The setting is on the package's own page, not in the repository settings.
EOF
