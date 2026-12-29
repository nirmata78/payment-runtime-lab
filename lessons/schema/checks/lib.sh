# The helpers of the checks. Each runs SQL on the practice database, prints one line, and shows what PostgreSQL answered.
#
#   accepts "what it proves" "SQL"            PostgreSQL has to take it
#   refuses "what it proves" 23514 "SQL"      PostgreSQL has to refuse it, with this error code
#   returns "what it proves" "value" "SQL"    the answer has to be exactly this
#
# They run as the owner of the tables. With AS=app in front, they run as the service. What follows the SQL goes to psql,
# for example: -v payment_id=…

passed=0 failed=0
if [ -t 1 ]; then green=$'\e[32m' red=$'\e[31m' dim=$'\e[2m' off=$'\e[0m'; else green='' red='' dim='' off=''; fi

run() { # run <sql> [psql options]: prints the answer or the error
  local sql=$1
  shift
  psql_as "${AS:-owner}" -q -At -v ON_ERROR_STOP=1 -v VERBOSITY=verbose "$@" 2>&1 <<<"$sql"
}

short() { # the error without its details
  sed -nE 's/^.*ERROR: +([0-9A-Z]{5}): (.*)$/\1: \2/p' <<<"$1" | head -n 1
}

meaning() {
  case $1 in
    23502) echo 'a NOT NULL that refuses it' ;;
    23503) echo 'a foreign key that refuses it' ;;
    23505) echo 'a unique key or index that refuses it' ;;
    23514) echo 'a CHECK that refuses it' ;;
    42501) echo 'permission denied' ;;
    trigger) echo 'your trigger refuses it' ;;
  esac
}

pass() { # pass <what> [what PostgreSQL said]
  passed=$((passed + 1))
  echo "${green}ok${off}    $1"
  [ -z "${2:-}" ] || echo "      ${dim}$2${off}"
}

fail() { # fail <what> <sql> <wanted> <got>
  failed=$((failed + 1))
  echo "${red}FAIL${off}  $1"
  [ -z "$2" ] || sed -e 's/^ */        /' -e '1s/^ */  ran   /' <<<"$2"
  echo "  want  $3"
  sed -e 's/^/        /' -e '1s/^ */  got   /' <<<"$4"
}

accepts() {
  local answer
  if answer=$(run "$2" "${@:3}"); then pass "$1"; else fail "$1" "$2" 'accepted' "$(short "$answer")"; fi
}

refuses() {
  local answer error
  if answer=$(run "$3" "${@:4}"); then
    fail "$1" "$3" "$(meaning "$2")" 'accepted'
    return
  fi
  error=$(short "$answer")
  # "trigger" stands for any code but class 42, which means a typo, a missing table or a missing right
  if [[ $error == "$2":* || ($2 == trigger && $error != 42*) ]]; then
    pass "$1" "${error#*: }"
  else
    fail "$1" "$3" "$(meaning "$2")" "$error"
  fi
}

returns() {
  local answer
  if ! answer=$(run "$3" "${@:4}"); then
    fail "$1" "$3" "${2:-no rows}" "$(short "$answer")"
  elif [ "$answer" = "$2" ]; then
    pass "$1"
  else
    fail "$1" "$3" "${2:-no rows}" "${answer:-no rows}"
  fi
}

# columns <table>: compares it with the drawing. One "name type" per line, with "?" where NULL is allowed.
columns() {
  local want got line name yours problems=''
  want=$(cat)
  got=$(run "SELECT attname || ' ' || replace(format_type(atttypid, atttypmod), 'timestamp with time zone', 'timestamptz')
                    || CASE WHEN attnotnull THEN '' ELSE '?' END
             FROM pg_attribute WHERE attrelid = '$1'::regclass AND attnum > 0 AND NOT attisdropped")
  while read -r line; do
    name=${line%% *}
    grep -Fxq "$line" <<<"$got" && continue
    yours=$(grep "^$name " <<<"$got" || echo 'not there')
    problems+="$name: the drawing says ${line#"$name "}, yours is ${yours#"$name "}"$'\n'
  done <<<"$want"
  if [ -z "$problems" ]; then
    pass "$1 has the columns of the drawing"
  else
    fail "$1 has the columns of the drawing" '' 'the names, types and NULLs of the drawing ("?" means that NULL is allowed)' "${problems%$'\n'}"
  fi
}

# After the last drawing of a lesson: the other checks need these columns, and would all fail without them.
columns_first() {
  [ "$failed" != 0 ] || return 0
  echo 'Fix the columns first. The other checks need them.'
  summary
}

# needs <table>…: the checks can't say anything useful before these tables exist
needs() {
  local table
  for table in "$@"; do
    if [ "$(run "SELECT to_regclass('$table') IS NOT NULL")" != t ]; then
      echo "There is no table \"$table\" yet. Write it first, then check again."
      exit 1
    fi
  done
}

# query <file>: your query without comments and without the last semicolon, so that a check can read from it
query() {
  sed 's/--.*$//' "$1" | tr '\n' ' ' | sed -e 's/;[[:space:]]*$//' -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//'
}

# written <file> [optional]: is there any SQL in it?
written() {
  [ -z "$(query "$1")" ] || return 0
  if [ "${2:-}" = optional ]; then
    echo "skip  $1 is optional, and still empty"
  else
    fail "$1 is written" '' 'your query' 'an empty file'
  fi
  return 1
}

# given <sql>: the rows that a check needs. If they don't fit into your tables, the checks after it can't run.
given() {
  local answer
  answer=$(run "$1") && return
  fail 'the checks can fill your tables with test data' "$1" 'accepted' "$(short "$answer")"
  summary
}

# account <currency> <type> [processor]: the ID of that account of merchant 42, which lesson 2 seeds
account() {
  local id
  id=$(run "SELECT account_id FROM account WHERE merchant_id = 42 AND currency = '$1' AND type = '$2' AND coalesce(processor, '') = '${3:-}'")
  [ -n "$id" ] || { echo "Merchant 42 has no $2 account in $1${3:+ for $3}. Seed it in lesson 2, then check again." >&2; return 1; }
  echo "$id"
}

uuid() { printf '00000000-0000-7000-8000-%012d' "$1"; }

summary() {
  echo
  if [ "$failed" = 0 ]; then
    echo "All $passed checks passed."
  else
    echo "$passed passed, $failed failed."
    exit 1
  fi
}
