#!/usr/bin/env bash
# Runs a command with the isolated test stack (compose.test.yaml) up, then tears the stack down again,
# whether the command passed, failed or was interrupted. A stack that was already running is left running.
# KEEP_TEST_ENV=1 keeps a stack this script started (for debugging). TEST_E2E=1 (the end-to-end targets) also
# starts the test worker and beat (compose profile e2e); any other run stops them, because unit and integration
# tests start their own in-process worker on the same test broker.
# Usage: scripts/with-test-env.sh <command> [args...]
set -euo pipefail
cd "$(dirname "$0")/.."

: "${TEST_POSTGRES_PORT:?}" "${TEST_REDIS_PORT:?}" "${TEST_API_PORT:?}" "${TEST_METRO_PORT:?}"
: "${TEST_ADMIN_PORT:?}" "${TEST_ADMIN_DOWN_PORT:?}"
: "${TEST_AUTH_PORT:?}" "${TEST_MAILPIT_PORT:?}" "${TEST_SMTP_PORT:?}" "${TEST_OAUTH_MOCK_PORT:?}" "${TEST_S3_PORT:?}"
compose=(docker compose -f compose.test.yaml -p heloyu-test)
# Every service, the e2e profile included: for down, logs and stop.
all=("${compose[@]}" --profile e2e)
e2e=${TEST_E2E:-0}

# Test ports must differ from each other and from every development port.
declare -A seen=()
for pair in "API_PORT=${API_PORT:-8000}" "POSTGRES_PORT=${POSTGRES_PORT:-5432}" "REDIS_PORT=${REDIS_PORT:-6379}" \
  "S3_PORT=${S3_PORT:-8333}" "MAILPIT_UI_PORT=${MAILPIT_UI_PORT:-8025}" "MAILPIT_SMTP_PORT=${MAILPIT_SMTP_PORT:-1025}" \
  "AUTH_PORT=${AUTH_PORT:-9999}" "dev Metro=8081" "dev admin=3001" \
  "TEST_AUTH_PORT=$TEST_AUTH_PORT" "TEST_MAILPIT_PORT=$TEST_MAILPIT_PORT" "TEST_SMTP_PORT=$TEST_SMTP_PORT" \
  "TEST_OAUTH_MOCK_PORT=$TEST_OAUTH_MOCK_PORT" "TEST_S3_PORT=$TEST_S3_PORT" \
  "TEST_POSTGRES_PORT=$TEST_POSTGRES_PORT" "TEST_REDIS_PORT=$TEST_REDIS_PORT" "TEST_API_PORT=$TEST_API_PORT" \
  "TEST_METRO_PORT=$TEST_METRO_PORT" "TEST_ADMIN_PORT=$TEST_ADMIN_PORT" "TEST_ADMIN_DOWN_PORT=$TEST_ADMIN_DOWN_PORT"; do
  name=${pair%=*} port=${pair##*=}
  if [[ -n ${seen[$port]:-} ]]; then
    echo "Port conflict: $name and ${seen[$port]} are both $port. Change TEST_*_PORT in .env." >&2
    exit 2
  fi
  seen[$port]=$name
done

# Throwaway auth keys for the test stack (git-ignored; generated once, never development keys).
test_keys=.cache/test-auth.env
scripts/auth-keys.sh "$test_keys" >/dev/null
set -a
# shellcheck disable=SC1090
source "$test_keys"
set +a

started=0
if [[ -z $("${compose[@]}" ps -q --status running 2>/dev/null) ]]; then started=1; fi

cleanup() {
  local status=$?
  if [[ $status != 0 && $status != 130 ]]; then
    # Keep the services' logs of a failed run (test data only; git-ignored) so a rare failure can be diagnosed.
    local dir
    dir=".cache/test-logs/$(date +%Y%m%d-%H%M%S)"
    mkdir -p "$dir"
    for service in api-test auth-test worker-test; do
      "${all[@]}" logs --no-color --timestamps "$service" >"$dir/$service.log" 2>&1 || true
    done
    echo "Test service logs kept in $dir" >&2
  fi
  if [[ $started == 1 && ${KEEP_TEST_ENV:-0} != 1 ]]; then
    echo "Stopping the test environment…"
    "${all[@]}" down -v --remove-orphans >/dev/null 2>&1 || true
  fi
  exit "$status"
}
trap cleanup EXIT
trap 'exit 130' INT TERM

if [[ $e2e == 1 ]]; then
  "${all[@]}" up -d --build --wait --quiet-pull
else
  "${compose[@]}" up -d --build --wait --quiet-pull
  "${all[@]}" stop worker-test beat-test >/dev/null 2>&1 || true
fi

# Docker Desktop can silently skip publishing a port that the host is using (e.g. as an ephemeral port).
for pair in "postgres=$TEST_POSTGRES_PORT" "redis=$TEST_REDIS_PORT" "api=$TEST_API_PORT" "auth=$TEST_AUTH_PORT" \
  "mailpit=$TEST_MAILPIT_PORT" "smtp=$TEST_SMTP_PORT" "oauth-mock=$TEST_OAUTH_MOCK_PORT" "s3=$TEST_S3_PORT"; do
  if ! timeout 3 bash -c "exec 3<>/dev/tcp/127.0.0.1/${pair##*=}" 2>/dev/null; then
    echo "Test ${pair%=*} is not reachable on 127.0.0.1:${pair##*=}; the port may be taken on the host." >&2
    echo "Pick another TEST_*_PORT in .env (below 32768 avoids ephemeral ranges)." >&2
    exit 2
  fi
done

"$@"
