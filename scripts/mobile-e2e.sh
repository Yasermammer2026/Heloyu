#!/usr/bin/env bash
# Maestro end-to-end tests on the Android emulator, against the isolated test API.
# Starts a separate test Metro (TEST_METRO_PORT) with EXPO_PUBLIC_API_URL pointing at the test API, so the
# development Metro, API and data are untouched. Metro and the adb reverse tunnels are removed on exit.
#
#   FLOWS="foundation design-system"  run only these top-level flows (default: every flow)
#   TAGS=i18n                          run only flows with these Maestro tags
#   E2E_CLEAN=1                        rebuild the test bundle from scratch (Metro --clear)
#   BEFORE_FLOWS="<command>"           run a command (e.g. the admin suite) first. The test database is always reset
#                                      (migrated and seeded) before the flows. Nothing overlaps the Metro bundle build or the device run: on a
#                                      memory-constrained host that overlap starved the emulator (ANR).
#   PREFLIGHT_DONE=1                   skip the device preflight (the Makefile already ran it)
#
# Results are never cached: every invocation runs its flows fresh.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${TEST_METRO_PORT:?}" "${TEST_API_PORT:?}"

t0=$SECONDS
phase() { echo "[e2e +$((SECONDS - t0))s] $*"; }

[[ ${PREFLIGHT_DONE:-0} == 1 ]] || scripts/mobile-preflight.sh
MAESTRO=$(command -v maestro || echo "$HOME/.maestro/bin/maestro")

flow_dir=apps/mobile/.maestro
targets=("$flow_dir")
if [[ -n ${FLOWS:-} ]]; then
  targets=()
  for flow in $FLOWS; do
    file="$flow_dir/${flow%.yaml}.yaml"
    if [[ ! -f $file || $file == "$flow_dir/config.yaml" ]]; then
      echo "Unknown flow '$flow'. Flows: $(find "$flow_dir" -maxdepth 1 -name '*.yaml' ! -name config.yaml -printf '%f\n' | sed 's/\.yaml$//' | sort | xargs)" >&2
      exit 2
    fi
    targets+=("$file")
  done
fi
tag_args=()
[[ -z ${TAGS:-} ]] || tag_args=(--include-tags "$TAGS")

if [[ -n ${BEFORE_FLOWS:-} ]]; then
  phase "running: $BEFORE_FLOWS"
  bash -c "$BEFORE_FLOWS"
  phase "done"
fi
# Always start the flows from a freshly migrated and seeded test database (guarded reset): a test stack left
# running from an earlier tree may hold an older schema.
phase "resetting the test database before the flows"
make --no-print-directory test-db-reset

# Never reuse a server on the test Metro port: it may be serving another configuration.
if owner=$(ss -Hltnp "sport = :$TEST_METRO_PORT" 2>/dev/null) && [[ -n $owner ]]; then
  echo "Port $TEST_METRO_PORT (TEST_METRO_PORT) is already in use; stop that process first:" >&2
  echo "$owner" >&2
  exit 2
fi

log=$(mktemp -t heloyu-test-metro.XXXXXX.log)
metro_pid=""
bundle_pid=""
cleanup() {
  local status=$?
  [[ -z $bundle_pid ]] || kill "$bundle_pid" 2>/dev/null || true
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
# Free emulator memory: stop cached background apps (only processes Android may kill anyway). Under memory
# pressure the debug build can miss Android's 5 s input deadline at cold start ("isn't responding").
timeout 15 adb shell am kill-all >/dev/null 2>&1 || true

# EXPO_PUBLIC_* values are inlined into the bundle, so the test bundle gets its own persistent Metro cache,
# keyed by the API URL: it is never mixed with the development cache (or a bundle for another test URL), and
# repeat runs skip the cold rebuild that --clear forced on every run. E2E_CLEAN=1 clears it.
api_url="http://localhost:$TEST_API_PORT"
cache_dir="$PWD/node_modules/.cache/metro-test-$(printf %s "$api_url" | sha256sum | cut -c1-12)"
mkdir -p "$cache_dir"
clear_flag=()
[[ ${E2E_CLEAN:-0} != 1 ]] || clear_flag=(--clear)

# setsid: Metro gets its own process group so cleanup stops it and all its children.
CI=1 EXPO_PUBLIC_API_URL="$api_url" REACT_NATIVE_PACKAGER_HOSTNAME=localhost EXPO_METRO_CACHE_OUTPUT_DIR="$cache_dir" \
  setsid pnpm --filter @heloyu/mobile exec expo start --dev-client --port "$TEST_METRO_PORT" "${clear_flag[@]}" >"$log" 2>&1 &
metro_pid=$!

for _ in $(seq 1 120); do
  curl -fsS "http://localhost:$TEST_METRO_PORT/status" 2>/dev/null | grep -q running && break
  kill -0 "$metro_pid" 2>/dev/null || { echo "Test Metro exited" >&2; exit 1; }
  sleep 1
done
curl -fsS "http://localhost:$TEST_METRO_PORT/status" | grep -q running || { echo "Test Metro did not start" >&2; exit 1; }
phase "test Metro up (${clear_flag[*]:-cache kept} in node_modules/.cache/$(basename "$cache_dir"))"

# Build the bundle up front, so the first flow doesn't wait for it.
curl -fsS -o /dev/null "http://localhost:$TEST_METRO_PORT/index.bundle?platform=android&dev=true&minify=false" &
bundle_pid=$!
wait "$bundle_pid" || true
bundle_pid=""
phase "bundle ready; running Maestro: ${targets[*]}"

"$MAESTRO" test "${targets[@]}" "${tag_args[@]}" \
  -e METRO_URL="http%3A%2F%2Flocalhost%3A$TEST_METRO_PORT" \
  -e MAILPIT_URL="http://127.0.0.1:$TEST_MAILPIT_PORT" \
  -e API_URL="http://127.0.0.1:$TEST_API_PORT" \
  --format junit --output "${MAESTRO_REPORT:-apps/mobile/maestro-report.xml}"
phase "Maestro finished"
