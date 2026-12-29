#!/usr/bin/env bash
# Checks the PostgreSQL that `make up` started: who can connect, and what each role may do.
# The CI job `compose` runs it, and so can you.
#
# It connects as a service will: over the container network, with a password. The image lets the
# Unix socket and 127.0.0.1 in without one, so a check from there would prove less.
set -euo pipefail
cd "$(dirname "$0")/.."

failed=0
# A new name for every run, so that a table left behind by an interrupted run isn't in the way. The time
# is part of it, because a process ID can come back.
table="role_check_$(date +%s)_$$"

# expect <what must be true> <regex> <output that must match it>
expect() {
  if [[ $3 =~ $2 ]]; then
    echo "ok    $1"
  else
    echo "FAIL  $1. Got: $3"
    failed=1
  fi
}

# sql <role> <database> <statement>: prints the result, or the error
sql() {
  docker compose exec -T -e PGPASSWORD="$1" postgres \
    psql -h postgres -U "$1" -d "$2" -At -c "$3" 2>&1 || true
}

# check_database <database> <the other service's database>
check_database() {
  local db=$1 other=$2 shared created
  expect "$db: the application role connects" "^${db}_app$" \
    "$(sql "${db}_app" "$db" 'SELECT current_user')"
  expect "$db: the application role can't create a table" 'permission denied for schema public' \
    "$(sql "${db}_app" "$db" "CREATE TABLE $table (id int)")"
  created=$(sql "${db}_owner" "$db" "CREATE TABLE $table (id int)")
  expect "$db: the owner role creates a table" '^CREATE TABLE$' "$created"
  if [[ $created == 'CREATE TABLE' ]]; then # otherwise it isn't ours to drop
    expect "$db: the application role can't drop that table" "must be owner of table $table" \
      "$(sql "${db}_app" "$db" "DROP TABLE $table")"
    expect "$db: the owner role drops it" '^DROP TABLE$' \
      "$(sql "${db}_owner" "$db" "DROP TABLE $table")"
  fi
  expect "$db: the application role creates a temporary table, which reconcile needs" '^CREATE TABLE$' \
    "$(sql "${db}_app" "$db" "CREATE TEMPORARY TABLE $table (id int)")"
  expect "$db: the other service's application role can't connect" 'permission denied for database' \
    "$(sql "${other}_app" "$db" 'SELECT 1')"
  for shared in postgres template1; do
    expect "$shared: ${db}_app can't connect" 'permission denied for database' \
      "$(sql "${db}_app" "$shared" 'SELECT 1')"
  done
}

expect 'the port is published on 127.0.0.1' '^127\.0\.0\.1:[0-9]+$' \
  "$(docker compose port postgres 5432 2>&1 || true)"
check_database ledger_java ledger_go
check_database ledger_go ledger_java

exit "$failed"
