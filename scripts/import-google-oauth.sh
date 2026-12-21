#!/usr/bin/env bash
# Imports a Google OAuth client into the git-ignored .env for LOCAL development (ADR 0001).
# Run it yourself; it prints no secret values.
#
#   scripts/import-google-oauth.sh ~/.config/heloyu/secrets/<client_secret_….json>
#
# The JSON is the file Google Cloud Console downloads for an OAuth client ("web" or "installed").
# Alternatively set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in your shell and run it with no argument.
# Afterwards: `make up` (GoTrue picks up the client) and add http://localhost:9999/callback as an
# authorised redirect URI on the client in Google Cloud Console.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ -f .env ]] || { echo ".env not found; run make setup first" >&2; exit 1; }

if [[ $# -ge 1 ]]; then
  [[ -r $1 ]] || { echo "cannot read $1" >&2; exit 1; }
  read -r id secret < <(python3 - "$1" <<'PY'
import json, sys
data = json.load(open(sys.argv[1]))
client = data.get("web") or data.get("installed") or data
print(client["client_id"], client["client_secret"])
PY
)
else
  id=${GOOGLE_CLIENT_ID:?pass the client JSON path or set GOOGLE_CLIENT_ID}
  secret=${GOOGLE_CLIENT_SECRET:?set GOOGLE_CLIENT_SECRET}
fi
[[ $id == *.apps.googleusercontent.com ]] || { echo "that doesn't look like a Google OAuth client id" >&2; exit 1; }

umask 077
tmp=$(mktemp)
grep -vE '^(GOOGLE_OAUTH_ENABLED|GOTRUE_EXTERNAL_GOOGLE_CLIENT_ID|GOTRUE_EXTERNAL_GOOGLE_SECRET|AUTH_OAUTH_PROVIDERS)=' .env >"$tmp" || true
providers=google
{
  cat "$tmp"
  echo "GOOGLE_OAUTH_ENABLED=true"
  echo "GOTRUE_EXTERNAL_GOOGLE_CLIENT_ID=$id"
  echo "GOTRUE_EXTERNAL_GOOGLE_SECRET=$secret"
  echo "AUTH_OAUTH_PROVIDERS=$providers"
} >.env
rm -f "$tmp"
chmod 600 .env
echo "Google OAuth client imported into .env (client id ends …${id: -30:8}). Now run: make up"
