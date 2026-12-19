#!/bin/sh
# Creates (idempotently) the separate GoTrue database `heloyu_auth`, owned by `supabase_auth_admin`.
# Run by the one-shot `auth-db-init` compose service on every `up`; safe on an existing volume.
# Needs PGHOST/PGUSER/PGPASSWORD/PGDATABASE for a superuser connection and AUTH_DB_PASSWORD.
set -eu
: "${AUTH_DB_PASSWORD:?AUTH_DB_PASSWORD is not set (run make auth-keys)}"

psql -v ON_ERROR_STOP=1 -v auth_pw="$AUTH_DB_PASSWORD" <<'SQL'
-- GoTrue's migrations grant read access to a role named `postgres`; it never logs in.
SELECT 'CREATE ROLE postgres NOLOGIN' WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'postgres') \gexec
SELECT 'CREATE ROLE supabase_auth_admin LOGIN NOINHERIT'
  WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'supabase_auth_admin') \gexec
SELECT format('ALTER ROLE supabase_auth_admin WITH LOGIN PASSWORD %L', :'auth_pw') \gexec
SELECT 'CREATE DATABASE heloyu_auth OWNER supabase_auth_admin'
  WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'heloyu_auth') \gexec
REVOKE ALL ON DATABASE heloyu_auth FROM PUBLIC;
SQL

psql -v ON_ERROR_STOP=1 -d heloyu_auth <<'SQL'
CREATE SCHEMA IF NOT EXISTS auth AUTHORIZATION supabase_auth_admin;
ALTER ROLE supabase_auth_admin SET search_path = auth;
SQL
echo "heloyu_auth ready"
