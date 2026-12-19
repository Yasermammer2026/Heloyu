#!/usr/bin/env bash
# Adds freshly generated local auth keys to an env file if it has none yet (never overwrites).
# Usage: scripts/auth-keys.sh <env-file>     (make auth-keys → .env; the test stack uses .cache/test-auth.env)
set -euo pipefail
cd "$(dirname "$0")/.."
file=${1:?usage: scripts/auth-keys.sh <env-file>}
if [[ -f $file ]] && grep -q '^AUTH_JWT_KEYS=' "$file"; then
  exit 0
fi
mkdir -p "$(dirname "$file")"
umask 077
{
  echo "# Local auth keys generated $(date -u +%Y-%m-%dT%H:%MZ) by scripts/auth-keys.sh (never real credentials)"
  (cd services/api && uv run --quiet python -m heloyu.cli gen-auth-keys)
} >>"$file"
echo "Added local auth keys to $file"
