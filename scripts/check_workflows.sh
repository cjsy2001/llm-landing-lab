#!/usr/bin/env bash
# Workflow, pin and scanner-exception checks (plan.md § Security controls, R-11, R-19).
# Exits 1 and names the file and line/entry for every violation; exits 2 if a tool cannot run (fail closed).
# YAML is read with the pinned yq container image; the image reference comes from `make print-yq-image`.
#
# Optional environment overrides (defaults are the repo's own files):
#   CW_WORKFLOWS_DIR   directory of workflows       (.github/workflows)
#   CW_CI_YML          the ci.yml to check          ($CW_WORKFLOWS_DIR/ci.yml)
#   CW_DEPLOY_YML      the deploy.yml to check      ($CW_WORKFLOWS_DIR/deploy.yml)
#   CW_MAKEFILE        Makefile                     (Makefile)
#   CW_TRIVYIGNORE     .trivyignore                 (.trivyignore)
#   CW_OSV_TOML        osv-scanner.toml             (osv-scanner.toml)
#   CW_HADOLINT_YAML   .hadolint.yaml (optional)    (.hadolint.yaml)
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
WF_DIR=${CW_WORKFLOWS_DIR:-$ROOT/.github/workflows}
CI_YML=${CW_CI_YML:-$WF_DIR/ci.yml}
DEPLOY_YML=${CW_DEPLOY_YML:-$WF_DIR/deploy.yml}
MAKEFILE=${CW_MAKEFILE:-$ROOT/Makefile}
TRIVYIGNORE=${CW_TRIVYIGNORE:-$ROOT/.trivyignore}
OSV_TOML=${CW_OSV_TOML:-$ROOT/osv-scanner.toml}
HADOLINT_YAML=${CW_HADOLINT_YAML:-$ROOT/.hadolint.yaml}
MAX_DAYS=90

errors=0
fail() { echo "check_workflows: FAIL: $*" >&2; errors=$((errors + 1)); }
die() { echo "check_workflows: ERROR: $*" >&2; exit 2; }

# ---- yq from the pinned container (never from the PATH) --------------------------------------
command -v docker >/dev/null 2>&1 || die "docker not found; yq runs from a pinned container, refusing to pass unchecked"
command -v make >/dev/null 2>&1 || die "make not found"
YQ_IMAGE=$(make -s -C "$ROOT" print-yq-image) || die "make print-yq-image failed"
case "$YQ_IMAGE" in *@sha256:*) ;; *) die "yq image '$YQ_IMAGE' is not pinned by digest" ;; esac

# yq EXPR FILE [yq flags]: file goes in on stdin, so any path works without a mount.
yq_run() {
  local expr=$1 file=$2
  shift 2
  docker run --rm -i "$YQ_IMAGE" "$@" "$expr" - <"$file"
}

# Run a yq query and put its output in $YQ_OUT; any failure stops the script (no silent pass).
yq_out() {
  YQ_OUT=$(yq_run "$@") || die "yq failed on $2"
}

is_date() { [ "$(date -u -d "$1" +%F 2>/dev/null)" = "$1" ]; }

# check_expiry LABEL DATE: DATE must be a real date, not past, at most MAX_DAYS ahead.
check_expiry() {
  local label=$1 d=$2 today days
  if ! [[ $d =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] || ! is_date "$d"; then
    fail "$label: expiry '$d' is not a valid YYYY-MM-DD date"
    return
  fi
  today=$(date -u +%F)
  days=$((($(date -u -d "$d" +%s) - $(date -u -d "$today" +%s)) / 86400))
  if [ "$days" -lt 0 ]; then
    fail "$label: expiry $d is already past; remove or renew the entry"
  elif [ "$days" -gt "$MAX_DAYS" ]; then
    fail "$label: expiry $d is $days days ahead (limit $MAX_DAYS)"
  fi
}

# ---- workflows: pins (a), continue-on-error (b), trivy version (e), ignore-unfixed and hadolint ignore (f, g) ----
WF_QUERY='
(.. | select(tag == "!!map") | select(has("uses")) | .uses | "USES|" + (line | tostring) + "|" + (. | tostring)),
(.. | select(tag == "!!map") | select(has("continue-on-error")) | .["continue-on-error"] | "COE|" + (line | tostring) + "|" + (. | tostring)),
(.. | select(tag == "!!map") | select(has("ignore-unfixed")) | .["ignore-unfixed"] | select((. | tostring | downcase) != "false") | "UNFIXED|" + (line | tostring) + "|" + (. | tostring)),
(.jobs[].steps[]? | select((.uses // "") | test("^aquasecurity/trivy-action@")) | select(((.with // {}).version // "") == "" or ((.with.version | tostring | downcase) | test("latest"))) | "TRIVY|" + (.uses | line | tostring) + "|" + .uses),
(.jobs[].steps[]? | select((.uses // "") | test("^hadolint/hadolint-action@")) | select((.with // {}) | has("ignore")) | "HADOLINT|" + (.uses | line | tostring) + "|" + .uses)'

shopt -s nullglob
workflows=("$WF_DIR"/*.yml "$WF_DIR"/*.yaml)
[ ${#workflows[@]} -gt 0 ] || die "no workflows found in $WF_DIR"
for f in "${workflows[@]}"; do
  yq_out "$WF_QUERY" "$f"
  while IFS='|' read -r kind line detail; do
    [ -n "$kind" ] || continue
    case "$kind" in
      USES)
        case "$detail" in
          ./*) ;;
          *@*) [[ ${detail##*@} =~ ^[0-9a-f]{40}$ ]] || fail "$f:$line: 'uses: $detail' is not pinned by a 40-hex SHA" ;;
          *) fail "$f:$line: 'uses: $detail' has no @<sha>" ;;
        esac ;;
      COE) fail "$f:$line: continue-on-error is not allowed (gates fail closed)" ;;
      UNFIXED) fail "$f:$line: ignore-unfixed must stay false, found '$detail'" ;;
      TRIVY) fail "$f:$line: $detail step has no 'version:' input or sets latest" ;;
      HADOLINT) fail "$f:$line: $detail step sets an 'ignore:' input; use inline '# hadolint ignore=<rule> # <reason>'" ;;
    esac
  done <<<"$YQ_OUT"
  if grep -nE 'TRIVY_IGNORE_UNFIXED|--ignore-unfixed' "$f" >/dev/null; then
    ln=$(grep -nE 'TRIVY_IGNORE_UNFIXED|--ignore-unfixed' "$f" | head -n1 | cut -d: -f1)
    fail "$f:$ln: ignore-unfixed in a workflow (env or flag); it must stay off"
  fi
done

# ---- ci.yml: every job is in ci-gate's needs (c); no job sets name: ----
if [ -f "$CI_YML" ]; then
  CI_QUERY='
(.jobs | keys | .[] | "JOB|" + .),
(.jobs["ci-gate"].needs | select(tag == "!!seq") | .[] | "NEED|" + .),
(.jobs["ci-gate"].needs | select(tag == "!!str") | "NEED|" + .),
(.jobs[] | select(has("name")) | "NAMED|" + (.name | line | tostring) + "|" + .name),
(.jobs["ci-gate"] | select(. != null) | "GATEIF|" + ((.if // "") | tostring))'
  yq_out "$CI_QUERY" "$CI_YML"
  jobs=() needs=() gateif="" have_gate=0
  while IFS='|' read -r kind a b; do
    case "$kind" in
      JOB) jobs+=("$a"); [ "$a" = ci-gate ] && have_gate=1 ;;
      NEED) needs+=("$a") ;;
      NAMED) fail "$CI_YML:$a: a job sets name: '$b'; the check context must be the job id" ;;
      GATEIF) gateif=$a ;;
    esac
  done <<<"$YQ_OUT"
  if [ "$have_gate" -eq 0 ]; then
    fail "$CI_YML: no ci-gate job"
  else
    case "$gateif" in *always\(\)*) ;; *) fail "$CI_YML: ci-gate must have 'if: always()' (got '$gateif')" ;; esac
    for j in "${jobs[@]}"; do
      [ "$j" = ci-gate ] && continue
      [[ " ${needs[*]} " == *" $j "* ]] || fail "$CI_YML: job '$j' is missing from ci-gate needs"
    done
  fi
elif [ -z "${CW_WORKFLOWS_DIR:-}" ] && [ -z "${CW_CI_YML:-}" ]; then
  fail "$CI_YML does not exist"
fi

# ---- deploy.yml: the deploy gate (D-012, D-013, D-018) ----
# scan holds no Azure credentials; app waits for scan; each plan is asserted before its apply;
# a manual run is possible; a running deploy is never cancelled.
# Every output line takes a value from the node it reports on: this yq prints a bare string
# constant even when the selection before it is empty.
if [ -f "$DEPLOY_YML" ]; then
  # $job below is a yq variable, not a shell one.
  # shellcheck disable=SC2016
  DEPLOY_QUERY='
(.jobs | keys | .[] | "JOB|" + .),
(.jobs.scan.steps[]? | select((.uses // "") | test("(?i)^azure/login@")) | "SCANLOGIN|" + (.uses | line | tostring)),
(.jobs.scan.permissions | select(tag == "!!map") | select(has("id-token")) | "SCANIDT|job|" + tag),
(.permissions | select(tag == "!!map") | select(has("id-token")) | "SCANIDT|workflow|" + tag),
(.permissions | select(tag == "!!str") | select(. == "write-all") | "SCANIDT|workflow|" + .),
(.jobs.scan.permissions | select(tag == "!!str") | select(. == "write-all") | "SCANIDT|job|" + .),
(.jobs.app.needs | select(tag == "!!seq") | .[] | "APPNEED|" + .),
(.jobs.app.needs | select(tag == "!!str") | "APPNEED|" + .),
(.jobs | to_entries | .[] | select(.key == "platform" or .key == "app") | .key as $job | .value.steps | to_entries | .[] | select((.value.run // "") | test("pytest tests/iac")) | "ASSERT|" + $job + "|" + (.key | tostring)),
(.jobs | to_entries | .[] | select(.key == "platform" or .key == "app") | .key as $job | .value.steps | to_entries | .[] | select((.value.run // "") | test("terraform[^\n]* apply")) | "APPLY|" + $job + "|" + (.key | tostring)),
(.on | select(tag == "!!map") | select(has("workflow_dispatch")) | "DISPATCH|" + tag),
("CANCEL|" + ((.concurrency | select(tag == "!!map") | .["cancel-in-progress"] | tostring) // "unset"))'
  yq_out "$DEPLOY_QUERY" "$DEPLOY_YML"
  d_jobs=" " app_needs=" " dispatch=0 cancel=unset
  declare -A first_assert=() first_apply=()
  while IFS='|' read -r kind a b; do
    case "$kind" in
      JOB) d_jobs+="$a " ;;
      SCANLOGIN) fail "$DEPLOY_YML:$a: the scan job has an azure/login step; it must hold no Azure credentials" ;;
      SCANIDT) fail "$DEPLOY_YML: the scan job can get an id-token ($a permissions); it must not" ;;
      APPNEED) app_needs+="$a " ;;
      ASSERT) [ -n "${first_assert[$a]:-}" ] || first_assert[$a]=$b ;;
      APPLY) [ -n "${first_apply[$a]:-}" ] || first_apply[$a]=$b ;;
      DISPATCH) dispatch=1 ;;
      CANCEL) cancel=$a ;;
    esac
  done <<<"$YQ_OUT"
  for j in platform image scan app; do
    [[ $d_jobs == *" $j "* ]] || fail "$DEPLOY_YML: no '$j' job"
  done
  [[ $app_needs == *" scan "* ]] || fail "$DEPLOY_YML: the app job must list 'scan' in needs"
  for j in platform app; do
    [[ $d_jobs == *" $j "* ]] || continue
    if [ -z "${first_assert[$j]:-}" ]; then
      fail "$DEPLOY_YML: job '$j' has no 'pytest tests/iac' step"
    elif [ -z "${first_apply[$j]:-}" ]; then
      fail "$DEPLOY_YML: job '$j' has no 'terraform apply' step"
    elif [ "${first_assert[$j]}" -ge "${first_apply[$j]}" ]; then
      fail "$DEPLOY_YML: job '$j' runs 'terraform apply' before 'pytest tests/iac'"
    fi
  done
  [ "$dispatch" -eq 1 ] || fail "$DEPLOY_YML: workflow_dispatch is not a trigger"
  [ "$cancel" = "false" ] || fail "$DEPLOY_YML: concurrency.cancel-in-progress must be false (got '$cancel')"
elif [ -z "${CW_WORKFLOWS_DIR:-}" ] && [ -z "${CW_DEPLOY_YML:-}" ]; then
  fail "$DEPLOY_YML does not exist"
fi

# ---- Makefile: docker run images by digest (d), no --ignore-unfixed (g) ----
[ -f "$MAKEFILE" ] || die "Makefile not found: $MAKEFILE"
# Join backslash continuations; keep the first line number of each logical line.
mapfile -t mk_lines < <(awk '
  { raw = $0 }
  cont { buf = buf " " raw; } 
  !cont { buf = raw; start = NR }
  { if (raw ~ /\\$/) { sub(/\\$/, "", buf); cont = 1 } else { print start "\t" buf; cont = 0 } }
' "$MAKEFILE")
for entry in "${mk_lines[@]}"; do
  ln=${entry%%$'\t'*}
  text=${entry#*$'\t'}
  case "$text" in "#"*) continue ;; esac
  if [[ $text == *"--ignore-unfixed"* ]]; then
    fail "$MAKEFILE:$ln: --ignore-unfixed in a recipe; it must stay off"
  fi
  if [[ $text == *"docker run"* ]]; then
    ok=0
    [[ $text == *"@sha256:"* ]] && ok=1
    # an image held in a variable: any $(VAR) whose definition carries @sha256:
    while [ "$ok" -eq 0 ] && [[ $text =~ \$\(([A-Za-z_][A-Za-z0-9_]*)\) ]]; do
      v=${BASH_REMATCH[1]}
      text=${text/"\$($v)"/}
      def=$(grep -E "^${v}[[:space:]]*[:?]?=" "$MAKEFILE" || true)
      [[ $def == *"@sha256:"* ]] && ok=1
    done
    [ "$ok" -eq 1 ] || fail "$MAKEFILE:$ln: docker run image is not pinned by @sha256: digest"
  fi
done

# ---- .trivyignore: id line needs exp:YYYY-MM-DD and a '# reason:' line right above, expiry <= 90 days (f) ----
[ -f "$TRIVYIGNORE" ] || fail "$TRIVYIGNORE does not exist (it must exist, with a header and no entries)"
if [ -f "$TRIVYIGNORE" ]; then
  prev="" n=0
  while IFS= read -r line || [ -n "$line" ]; do
    n=$((n + 1))
    trimmed=${line#"${line%%[![:space:]]*}"}
    if [ -z "$trimmed" ] || [[ $trimmed == "#"* ]]; then prev=$trimmed; continue; fi
    id=${trimmed%%[[:space:]]*}
    if [[ $trimmed =~ exp:([^[:space:]]*) ]]; then
      check_expiry "$TRIVYIGNORE:$n ($id)" "${BASH_REMATCH[1]}"
    else
      fail "$TRIVYIGNORE:$n ($id): no exp:YYYY-MM-DD expiry"
    fi
    [[ $prev =~ ^#[[:space:]]*reason:[[:space:]]*[^[:space:]] ]] || fail "$TRIVYIGNORE:$n ($id): no '# reason: <why>' line directly above"
    prev=$trimmed
  done <"$TRIVYIGNORE"
fi

# ---- osv-scanner.toml: each [[IgnoredVulns]] needs effectiveUntil (<= 90 days) and reason (f) ----
[ -f "$OSV_TOML" ] || fail "$OSV_TOML does not exist (it must exist, with a header and no entries)"
if [ -f "$OSV_TOML" ]; then
  # OSV-Scanner documents a bare TOML date (effectiveUntil = 2027-01-06), which this yq cannot
  # read ("unsupported type LocalDate"), so bare dates are quoted in a temp copy before parsing.
  osv_tmp=$(mktemp) || die "mktemp failed"
  trap 'rm -f "$osv_tmp"' EXIT
  sed -E 's/^([[:space:]]*effectiveUntil[[:space:]]*=[[:space:]]*)([0-9]{4}-[0-9]{2}-[0-9]{2})([[:space:]]*(#.*)?)$/\1"\2"\3/' \
    "$OSV_TOML" >"$osv_tmp" || die "sed failed on $OSV_TOML"
  YQ_OUT=$(yq_run '(.IgnoredVulns // []) | to_entries | .[] | "E|" + (.key + 1 | tostring) + "|" + (.value.id // "?") + "|" + ((.value.effectiveUntil // "") | tostring) + "|" + ((.value.reason // "") | tostring)' "$osv_tmp" -p toml) || die "yq failed on $OSV_TOML"
  while IFS='|' read -r kind idx id until reason; do
    [ "$kind" = E ] || continue
    label="$OSV_TOML entry #$idx (id $id)"
    if [ -z "$until" ]; then fail "$label: no effectiveUntil"; else check_expiry "$label" "${until:0:10}"; fi
    [ -n "${reason//[[:space:]]/}" ] || fail "$label: no reason"
  done <<<"$YQ_OUT"
fi

# ---- .hadolint.yaml: no ignored: list (f) ----
for h in "$HADOLINT_YAML" "${HADOLINT_YAML%.yaml}.yml"; do
  [ -f "$h" ] || continue
  yq_out 'select(has("ignored")) | "IGN|" + (.ignored | line | tostring)' "$h"
  if [ -n "$YQ_OUT" ]; then fail "$h:${YQ_OUT##*|}: 'ignored:' list is not allowed; use inline '# hadolint ignore=<rule> # <reason>'"; fi
done

if [ "$errors" -gt 0 ]; then
  echo "check_workflows: $errors violation(s)" >&2
  exit 1
fi
echo "check_workflows: ok"
