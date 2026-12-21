#!/usr/bin/env bash
# Turn infra/fallbacks.txt into the arguments that select a fallback (plan.md "Fallback switch").
#
#   scripts/fallback_args.sh [FILE]      (default: infra/fallbacks.txt)
#
# Comments and blank lines are dropped. It prints two `name=value` lines, in the form that
# $GITHUB_OUTPUT takes:
#   tf_var=["a018"]                  for `terraform plan -var "fallbacks=<value>"`
#   pytest_args=--fallback a018      for `pytest tests/iac ... <value>`
# With no value in the file: `tf_var=[]` and an empty `pytest_args=`.
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
FILE=${1:-$ROOT/infra/fallbacks.txt}
[ -f "$FILE" ] || { echo "fallback_args: ERROR: file not found: $FILE" >&2; exit 1; }

tf_var="" pytest_args=""
while IFS= read -r line || [ -n "$line" ]; do
  value=${line%%#*}
  value=${value//[[:space:]]/}
  case "$value" in
    "") continue ;;
    a014 | a018) ;;
    *) echo "fallback_args: ERROR: $FILE: unknown fallback '$value' (known: a014, a018)" >&2; exit 1 ;;
  esac
  tf_var+="${tf_var:+,}\"$value\""
  pytest_args+="${pytest_args:+ }--fallback $value"
done <"$FILE"

echo "tf_var=[$tf_var]"
echo "pytest_args=$pytest_args"
