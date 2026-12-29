#!/usr/bin/env bash
# The practice database of the schema lessons, and the checks of your exercises.
#
#   ./practice.sh start      start PostgreSQL in Docker: the project's image, databases and roles, as a copy of its own
#   ./practice.sh check 3    build an empty database from your SQL for lessons 1 to 3, then try to break lesson 3
#   ./practice.sh check all  every lesson, one after the other, until one of them fails
#   ./practice.sh psql       look around as the owner of the tables; `psql app` connects as the service
#   ./practice.sh stop       delete the copy with its data. Your SQL files stay
#
# `check` empties the practice database first, so tables that you made by hand in psql are gone after it. Keep what you
# want to keep in sql/.
#
# The copy listens on 127.0.0.1:5434 and never touches the database of `make up`. PRACTICE_PORT changes the port.
set -euo pipefail
cd "$(dirname "$0")"

export COMPOSE_PROJECT_NAME=schema-practice POSTGRES_PORT=${PRACTICE_PORT:-5434}
container=$COMPOSE_PROJECT_NAME-postgres-1

# psql_as <owner|app> [psql options]: as in deploy/postgres/init.sql, each role's password is its own name
psql_as() {
  local role=ledger_java_$1
  shift
  docker exec -i -e PGPASSWORD="$role" "$container" psql -X -h postgres -U "$role" -d ledger_java "$@"
}

is_running() {
  [ "$(docker inspect --format '{{.State.Health.Status}}' "$container" 2>/dev/null)" = healthy ]
}

need_database() {
  is_running || { echo 'The practice database is not running. Start it with: ./practice.sh start' >&2; exit 1; }
}

# load <file>: runs one of your files as a migration tool would, all of it or nothing
load() {
  local answer
  if ! answer=$(psql_as owner -q --single-transaction -v ON_ERROR_STOP=1 -f - <"$1" 2>&1); then
    printf '%s\n\n%s has an error, so nothing was checked.\n' "${answer//psql:<stdin>/$1}" "$1"
    exit 1
  fi
  [ -z "$answer" ] || printf '%s\n' "${answer//psql:<stdin>/$1}"
}

check() {
  local n=$1 i
  need_database
  # Everything the owner made goes away: tables, functions and grants. It waits for a session that still uses them.
  if ! psql_as owner -q -v ON_ERROR_STOP=1 >/dev/null 2>&1 <<<"SET lock_timeout = '3s'; DROP OWNED BY ledger_java_owner CASCADE;"; then
    echo 'Another session has a transaction open. End it with COMMIT or ROLLBACK, then check again.' >&2
    exit 1
  fi
  for ((i = 1; i <= n; i++)); do
    load "$(echo sql/"$i"_*.sql)"
  done
  echo "Lesson $n"
  source checks/lib.sh
  source "checks/lesson-$n.sh"
  summary
}

case ${1:-} in
  start)
    docker compose -f ../../deploy/compose.yaml up --detach --wait postgres
    echo 'Ready. Write your SQL in sql/, then: ./practice.sh check 1'
    ;;
  check)
    case ${2:-} in
      [1-7]) check "$2" ;;
      all) for n in 1 2 3 4 5 6 7; do check "$n"; echo; done ;;
      *) echo 'Which lesson? For example: ./practice.sh check 1' >&2; exit 2 ;;
    esac
    ;;
  psql)
    need_database
    role=ledger_java_${2:-owner}
    tty=()
    [ ! -t 0 ] || tty=(-t)
    exec docker exec -i ${tty[@]+"${tty[@]}"} -e PGPASSWORD="$role" "$container" psql -h postgres -U "$role" -d ledger_java
    ;;
  stop)
    docker compose -f ../../deploy/compose.yaml down --volumes
    ;;
  *)
    sed -n '2,/^set /p' "$0" | sed -e '/^set /d' -e 's/^# \{0,1\}//'
    exit 2
    ;;
esac
