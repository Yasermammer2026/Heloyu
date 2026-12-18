#!/usr/bin/env bash
# Maestro end-to-end tests on the Android emulator, against the isolated test API.
# Starts a separate test Metro (TEST_METRO_PORT) with EXPO_PUBLIC_API_URL pointing at the test API, so the
# development Metro, API and data are untouched. Metro and the adb reverse tunnels are removed on exit.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${TEST_METRO_PORT:?}" "${TEST_API_PORT:?}"

MAESTRO=$(command -v maestro || echo "$HOME/.maestro/bin/maestro")
[[ -x $MAESTRO ]] || { echo "Maestro is not installed: see docs/testing.md#maestro" >&2; exit 2; }

if ! devices=$(timeout 15 adb devices 2>&1); then
  echo "adb did not answer. On Windows run: adb kill-server; adb start-server" >&2
  exit 2
fi
grep -qE '^\S+\s+device$' <<<"$devices" || { printf "No emulator/device connected (adb devices):\n%s\n" "$devices" >&2; exit 2; }
timeout 15 adb shell pm path com.heloyu.app >/dev/null ||
  { echo "Heloyu development build is not installed: run make android once" >&2; exit 2; }

log=$(mktemp -t heloyu-test-metro.XXXXXX.log)
metro_pid=""
cleanup() {
  local status=$?
  if [[ -n $metro_pid ]]; then kill -- "-$metro_pid" 2>/dev/null || true; wait "$metro_pid" 2>/dev/null || true; fi
  timeout 10 adb reverse --remove "tcp:$TEST_METRO_PORT" >/dev/null 2>&1 || true
  timeout 10 adb reverse --remove "tcp:$TEST_API_PORT" >/dev/null 2>&1 || true
  [[ $status == 0 ]] || { echo "--- test Metro log ($log) ---" >&2; tail -40 "$log" >&2; }
  exit "$status"
}
trap cleanup EXIT
trap 'exit 130' INT TERM

timeout 15 adb reverse "tcp:$TEST_METRO_PORT" "tcp:$TEST_METRO_PORT" >/dev/null
timeout 15 adb reverse "tcp:$TEST_API_PORT" "tcp:$TEST_API_PORT" >/dev/null

# setsid: Metro gets its own process group so cleanup stops it and all its children.
# --clear: EXPO_PUBLIC_* values are inlined, so never reuse a bundle cached with the development URL.
CI=1 EXPO_PUBLIC_API_URL="http://localhost:$TEST_API_PORT" REACT_NATIVE_PACKAGER_HOSTNAME=localhost \
  setsid pnpm --filter @heloyu/mobile exec expo start --dev-client --port "$TEST_METRO_PORT" --clear >"$log" 2>&1 &
metro_pid=$!

for _ in $(seq 1 120); do
  curl -fsS "http://localhost:$TEST_METRO_PORT/status" 2>/dev/null | grep -q running && break
  kill -0 "$metro_pid" 2>/dev/null || { echo "Test Metro exited" >&2; exit 1; }
  sleep 1
done
curl -fsS "http://localhost:$TEST_METRO_PORT/status" | grep -q running || { echo "Test Metro did not start" >&2; exit 1; }
# Build the bundle once up front, so the first flow doesn't time out waiting for it.
curl -fsS -o /dev/null "http://localhost:$TEST_METRO_PORT/index.bundle?platform=android&dev=true&minify=false" || true

"$MAESTRO" test apps/mobile/.maestro \
  -e METRO_URL="http%3A%2F%2Flocalhost%3A$TEST_METRO_PORT" \
  --format junit --output "${MAESTRO_REPORT:-apps/mobile/maestro-report.xml}"
