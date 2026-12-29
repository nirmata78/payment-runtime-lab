needs idempotency_key outbox_event

columns idempotency_key <<'END'
merchant_id bigint
idem_key text
request_hash bytea
state text
attempt_ref uuid?
response_status integer?
response_body text?
created_at timestamptz
expires_at timestamptz
END
columns outbox_event <<'END'
event_id uuid
merchant_id bigint
payment_id uuid
event_type text
payload jsonb
status text
attempts integer
next_attempt_at timestamptz
created_at timestamptz
END
columns_first

given "INSERT INTO merchant (merchant_id, fee_bps, webhook_url, webhook_secret) OVERRIDING SYSTEM VALUE VALUES (9001, 300, 'http://localhost/hook', 'test');
       INSERT INTO payment (payment_id, merchant_id, amount_minor, currency) VALUES ('$(uuid 1)', 42, 10000, 'USD');
       INSERT INTO payment_attempt (attempt_ref, payment_id, merchant_id, kind, processor) VALUES ('$(uuid 101)', '$(uuid 1)', 42, 'CHARGE', 'psp-a')"

echo 'Idempotency keys'
key() { # the statement of the architecture, §5. RETURNING shows whether this request got the key.
  echo "INSERT INTO idempotency_key (merchant_id, idem_key, request_hash, state) VALUES ($1, 'K-9', sha256('$2'), 'IN_PROGRESS')
   ON CONFLICT DO NOTHING RETURNING 'mine'"
}
AS=app returns 'the first request gets the key' 'mine' "$(key 42 'a lamp')"
AS=app returns 'the second one does not' '' "$(key 42 'a lamp')"
AS=app returns 'another merchant may use the same key' 'mine' "$(key 9001 'a lamp')"
AS=app accepts 'a key remembers its attempt' "UPDATE idempotency_key SET attempt_ref = '$(uuid 101)' WHERE merchant_id = 42"
refuses 'refuses a second key for the same attempt' 23505 "UPDATE idempotency_key SET attempt_ref = '$(uuid 101)' WHERE merchant_id = 9001"
refuses 'refuses an attempt that does not exist' 23503 "UPDATE idempotency_key SET attempt_ref = '$(uuid 999)' WHERE merchant_id = 9001"
returns 'a key expires after 7 days' 't' "SELECT DISTINCT expires_at = created_at + interval '7 days' FROM idempotency_key"
refuses 'refuses a key for a merchant who does not exist' 23503 "$(key 999999 'a lamp')"
refuses 'refuses a hash that is not 32 bytes long' 23514 "UPDATE idempotency_key SET request_hash = 'short'"
refuses 'refuses an unknown state' 23514 "UPDATE idempotency_key SET state = 'BROKEN'"
refuses 'refuses COMPLETED without the answer' 23514 "UPDATE idempotency_key SET state = 'COMPLETED'"
refuses 'refuses COMPLETED with half of the answer' 23514 "UPDATE idempotency_key SET state = 'COMPLETED', response_status = 201"
refuses 'refuses an answer while the request still runs' 23514 "UPDATE idempotency_key SET response_status = 201, response_body = '{}'"
body='{"status":"CAPTURED",  "amount_minor":10000}'
AS=app accepts 'the service stores the answer' \
  "UPDATE idempotency_key SET state = 'COMPLETED', response_status = 201, response_body = '$body' WHERE merchant_id = 42"
AS=app returns 'and gets the same bytes back' "$body" "SELECT response_body FROM idempotency_key WHERE merchant_id = 42"
AS=app returns 'the service releases a key: that deletes it' 'released' "DELETE FROM idempotency_key WHERE merchant_id = 9001 RETURNING 'released'"

echo 'Outbox events'
AS=app accepts 'the service writes an event' \
  "INSERT INTO outbox_event (event_id, merchant_id, payment_id, event_type, payload)
   VALUES ('$(uuid 501)', 42, '$(uuid 1)', 'payment.captured', '{\"version\": 2}')"
returns 'an event starts as PENDING, never tried, due at once' 'PENDING, 0, t' \
  "SELECT status || ', ' || attempts || ', ' || (next_attempt_at <= now())::text::char(1) FROM outbox_event"
refuses 'refuses an unknown status' 23514 "UPDATE outbox_event SET status = 'LOST'"
refuses 'refuses fewer than 0 attempts' 23514 "UPDATE outbox_event SET attempts = -1"
refuses 'refuses an event without a payment' 23502 "UPDATE outbox_event SET payment_id = NULL"
AS=app refuses 'the service cannot delete an event' 42501 "DELETE FROM outbox_event"
returns 'an index covers only the events that still have to go out' 't' \
  "SELECT EXISTS (SELECT FROM pg_index WHERE indrelid = 'outbox_event'::regclass AND indpred IS NOT NULL)"

if written sql/q6_claim.sql; then
  claim=$(cat sql/q6_claim.sql)
  sixty="TRUNCATE outbox_event;
         INSERT INTO outbox_event (event_id, merchant_id, payment_id, event_type, payload, status, next_attempt_at)
         SELECT uuidv7(), 42, '$(uuid 1)', 'payment.captured', '{}',
                CASE WHEN n <= 60 OR n > 80 THEN 'PENDING' WHEN n <= 70 THEN 'DELIVERED' ELSE 'PARKED' END,
                CASE WHEN n > 80 THEN now() + interval '1 hour' ELSE now() - interval '1 minute' END
         FROM generate_series(1, 90) n"
  count() { grep -Ec '^[0-9a-f-]{36}$' <<<"$1" || true; }
  given "$sixty"
  first=$(AS=app run "$claim") || true
  second=$(AS=app run "$claim") || true
  third=$(AS=app run "$claim") || true
  [ -z "$(short "$first")" ] || fail 'q6 runs' '' 'accepted' "$(short "$first")"
  returns 'q6 claims 50 of the 60 events that are due, then 10, then none' '50, 10, 0' \
    "SELECT '$(count "$first"), $(count "$second"), $(count "$third")'"
  returns 'q6 moves them 30 seconds ahead' '60' \
    "SELECT count(*) FROM outbox_event WHERE next_attempt_at BETWEEN now() + interval '15 seconds' AND now() + interval '31 seconds'"
  given "$sixty"
  busy=$(mktemp)
  AS=app run "BEGIN; ${claim%;}; SELECT pg_sleep(2); COMMIT;" >"$busy" &
  sleep 1
  other=$(AS=app run "SET lock_timeout = '300ms'; $claim") || true
  wait
  first=$(cat "$busy")
  rm "$busy"
  if [ "$(count "$first")" = 50 ] && [ "$(count "$other")" = 10 ]; then
    pass 'two pollers in the same moment: one gets 50, the other gets the other 10 without waiting'
  else
    fail 'two pollers in the same moment: one gets 50, the other gets the other 10 without waiting' '' \
      'the second poller skips what the first one has locked' "$(count "$other") events. $(short "$other")"
  fi
fi
