#!/usr/bin/env bash
# Local smoke check (stage 1): stub ingest into a temporary index, start the app on a free
# port, ask the parental-leave question and require at least one citation. The app is stopped
# on every exit path. Needs only uv, curl and jq. Never touches data/index/.
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$ROOT"

for tool in uv curl jq; do
  command -v "$tool" >/dev/null 2>&1 || { echo "smoke-local: missing tool: $tool" >&2; exit 1; }
done

# Everything this script starts uses the stub provider and a throwaway index.
export PROVIDER=stub
export ENV=local
TMP=$(mktemp -d)
export INDEX_PATH="$TMP/hr-stub.sqlite"
LOG="$TMP/server.log"
SERVER_PID=""
OWN_GROUP=0
if [ -z "${SMOKE_NO_SETSID:-}" ] && command -v setsid >/dev/null 2>&1; then
  OWN_GROUP=1
fi

stop_server() {
  if [ "$OWN_GROUP" -eq 1 ]; then
    kill "-$1" -- "-$SERVER_PID" 2>/dev/null || true
  else
    pkill "-$1" -P "$SERVER_PID" 2>/dev/null || true
    kill "-$1" "$SERVER_PID" 2>/dev/null || true
  fi
}

server_alive() {
  if [ "$OWN_GROUP" -eq 1 ]; then
    kill -0 -- "-$SERVER_PID" 2>/dev/null
  else
    kill -0 "$SERVER_PID" 2>/dev/null || pgrep -P "$SERVER_PID" >/dev/null 2>&1
  fi
}

cleanup() {
  local status=$?
  trap - EXIT
  if [ -n "$SERVER_PID" ]; then
    # `uv run` is the parent of the uvicorn process. With setsid the server has its own
    # process group and one signal reaches both; without it (macOS has no setsid) the
    # children are signalled by parent pid, then `uv run` itself.
    stop_server TERM
    for _ in $(seq 1 50); do
      server_alive || break
      sleep 0.1
    done
    stop_server KILL
    wait "$SERVER_PID" 2>/dev/null || true
  fi
  rm -rf "$TMP"
  exit "$status"
}
trap cleanup EXIT

fail() {
  echo "smoke-local: FAIL: $*" >&2
  if [ -s "$LOG" ]; then
    echo "--- server log ---" >&2
    cat "$LOG" >&2
  fi
  exit 1
}

PORT=$(uv run python -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1]); s.close()')
BASE="http://127.0.0.1:$PORT"

echo "smoke-local: ingest (stub provider, temporary index)"
uv run hrbot ingest data/corpus

echo "smoke-local: starting the app on $BASE"
SERVER=(uv run uvicorn hrbot.api.app:create_app --factory --host 127.0.0.1 --port "$PORT")
if [ "$OWN_GROUP" -eq 1 ]; then
  setsid "${SERVER[@]}" >"$LOG" 2>&1 &
else
  "${SERVER[@]}" >"$LOG" 2>&1 &
fi
SERVER_PID=$!

ready=0
for _ in $(seq 1 60); do
  if ! kill -0 "$SERVER_PID" 2>/dev/null; then
    fail "the server exited before /healthz answered"
  fi
  if [ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 2 "$BASE/healthz" || true)" = "200" ]; then
    ready=1
    break
  fi
  sleep 0.5
done
[ "$ready" -eq 1 ] || fail "/healthz did not return 200 within 30 seconds"

echo "smoke-local: asking the parental-leave question"
BODY="$TMP/response.json"
code=$(curl -s -o "$BODY" -w '%{http_code}' --max-time 30 \
  -H 'Content-Type: application/json' \
  -d '{"question":"How many days of parental leave do I get?"}' \
  "$BASE/v1/ask") || fail "the request to /v1/ask failed"
[ "$code" = "200" ] || fail "POST /v1/ask returned HTTP $code: $(cat "$BODY")"

count=$(jq '.citations | length' "$BODY") || fail "the response is not valid JSON"
jq -e '.citations | length >= 1' "$BODY" >/dev/null || fail "the response has no citation"

echo "answer: $(jq -r '.answer' "$BODY")"
jq -r '.citations[] | "citation: \(.document_id)  \(.snippet[0:80])"' "$BODY"
echo "smoke-local: ok ($count citations)"
