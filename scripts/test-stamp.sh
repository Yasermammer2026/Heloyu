#!/usr/bin/env bash
# Runs a non-device test gate, or reuses its earlier success for an identical input.
#
#   scripts/test-stamp.sh <gate> [satisfied-by-gate...] -- <command> [args...]
#
# The key is the exact working tree (tracked + untracked files, .gitignore honoured) plus an environment
# fingerprint: Node, pnpm, uv, Python and Docker versions, the image IDs of the test stack's base images, and
# the non-secret test port settings. Lockfiles are part of the tree. Nothing secret (no .env content, no
# credentials) is read into the key or written to the stamp.
#
# A stamp (.cache/test-results/<gate>-<key>) is written atomically only when the command exits 0 and the tree
# did not change while it ran. Failed or interrupted runs never write one. A stamp of a "satisfied-by" gate
# (a superset, e.g. check for test) is also accepted.
#
# FORCE=1, RELEASE=1 or CI=true always run fresh. End-to-end suites (Playwright, Maestro) never use this.
set -euo pipefail
cd "$(dirname "$0")/.."

usage() { echo "usage: $0 <gate> [satisfied-by...] -- <command...>" >&2; exit 2; }
[[ $# -ge 3 ]] || usage
gate=$1; shift
accepted=("$gate")
while [[ $# -gt 0 && $1 != -- ]]; do accepted+=("$1"); shift; done
[[ ${1:-} == -- ]] || usage
shift
[[ $# -gt 0 ]] || usage

dir=.cache/test-results

tree_hash() {
  local index
  index=$(mktemp)
  # A private copy of the index: the real index (staging) is never modified.
  cp "$(git rev-parse --git-path index)" "$index" 2>/dev/null || true
  GIT_INDEX_FILE=$index git add -A >/dev/null 2>&1
  GIT_INDEX_FILE=$index git write-tree
  rm -f "$index"
}

fingerprint() {
  echo "node $(node --version 2>/dev/null || echo none)"
  echo "pnpm $(pnpm --version 2>/dev/null || echo none)"
  echo "uv $(uv --version 2>/dev/null || echo none)"
  echo "python $(services/api/.venv/bin/python --version 2>/dev/null || echo none)"
  echo "docker $(timeout 10 docker version --format '{{.Server.Version}}' 2>/dev/null || echo none)"
  local image id
  # Base images of the test stack, and the API test image built from this tree (rebuilt only if its inputs or
  # base images changed, so its ID is stable for an identical tree).
  for image in $(grep -hoE '^\s*image:\s*\S+|^FROM\s+\S+|COPY --from=\S+' compose.test.yaml infrastructure/docker/api.Dockerfile |
    sed -E 's/^\s*image:\s*//; s/^FROM\s+//; s/^COPY --from=//' | grep -v '^builder$' | sort -u); do
    id=$(timeout 10 docker image inspect --format '{{.Id}}' "$image" 2>/dev/null) || id=""
    echo "image $image ${id:-not-present-locally}"
  done
  local name
  for name in API_PORT POSTGRES_PORT REDIS_PORT TEST_POSTGRES_PORT TEST_REDIS_PORT TEST_API_PORT TEST_METRO_PORT \
    TEST_ADMIN_PORT TEST_ADMIN_DOWN_PORT; do
    echo "setting $name=${!name:-}"
  done
}

tree=$(tree_hash)
env_lines=$(fingerprint)
key="$tree-$(sha256sum <<<"$env_lines" | cut -c1-16)"

if [[ ${FORCE:-0} != 1 && ${RELEASE:-0} != 1 && ${CI:-} != true ]]; then
  for name in "${accepted[@]}"; do
    stamp="$dir/$name-$key"
    if [[ -f $stamp ]]; then
      echo "REUSED  $gate: '$name' passed for this exact tree and environment at $(sed -n 's/^passed_at //p' "$stamp") (tree ${tree:0:10}, env ${key##*-}). FORCE=1 reruns it."
      exit 0
    fi
  done
fi

echo "FRESH   $gate: running (tree ${tree:0:10}, env ${key##*-})"
started=$(date -u +%FT%TZ)
status=0
"$@" || status=$?
if [[ $status != 0 ]]; then
  echo "FAILED  $gate (exit $status): no stamp written" >&2
  exit "$status"
fi
if [[ $(tree_hash) != "$tree" ]]; then
  echo "PASSED  $gate, but files changed while it ran: no stamp written"
  exit 0
fi
# The stamp is keyed on the environment as it was when the gate passed (e.g. the API test image it built).
env_lines=$(fingerprint)
key="$tree-$(sha256sum <<<"$env_lines" | cut -c1-16)"
mkdir -p "$dir"
tmp=$(mktemp "$dir/.tmp.XXXXXX")
{
  echo "gate $gate"
  echo "tree $tree"
  echo "started_at $started"
  echo "passed_at $(date -u +%FT%TZ)"
  echo "$env_lines"
} >"$tmp"
mv -f "$tmp" "$dir/$gate-$key"
echo "PASSED  $gate (fresh run; stamp for tree ${tree:0:10}, env ${key##*-})"
