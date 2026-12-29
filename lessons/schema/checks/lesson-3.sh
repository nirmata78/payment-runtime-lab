needs payment_attempt refund

columns payment <<'END'
payment_id uuid
merchant_id bigint
amount_minor bigint
currency text
state text
decline_reason text?
refunded_minor bigint
version bigint
created_at timestamptz
updated_at timestamptz
END
columns refund <<'END'
refund_id uuid
payment_id uuid
merchant_id bigint
amount_minor bigint
state text
decline_reason text?
created_at timestamptz
updated_at timestamptz
END
columns payment_attempt <<'END'
attempt_ref uuid
payment_id uuid
refund_id uuid?
merchant_id bigint
kind text
processor text
processor_ref text?
state text
next_inquire_at timestamptz?
resolved_at timestamptz?
settled_at timestamptz?
created_at timestamptz
END
columns_first

given "INSERT INTO payment (payment_id, merchant_id, amount_minor, currency) VALUES ('$(uuid 1)', 42, 10000, 'USD'), ('$(uuid 2)', 42, 5000, 'USD')"
returns 'a payment starts with version 1 and nothing refunded' '1, 0' \
  "SELECT version || ', ' || refunded_minor FROM payment WHERE payment_id = '$(uuid 1)'"

lamp="WHERE payment_id = '$(uuid 1)'"
accepts 'refunds can reach the full amount' "UPDATE payment SET refunded_minor = 10000 $lamp"
refuses 'refunds cannot go above it' 23514 "UPDATE payment SET refunded_minor = 10001 $lamp"
refuses 'or below 0' 23514 "UPDATE payment SET refunded_minor = -1 $lamp"
refuses 'refuses DECLINED without a reason' 23514 "UPDATE payment SET state = 'DECLINED' $lamp"
refuses 'refuses a reason on a CAPTURED payment' 23514 "UPDATE payment SET state = 'CAPTURED', decline_reason = 'NOT_SENT' $lamp"
refuses 'refuses an unknown reason' 23514 "UPDATE payment SET state = 'DECLINED', decline_reason = 'BAD_LUCK' $lamp"

back="INSERT INTO refund (refund_id, payment_id, merchant_id, amount_minor) VALUES"
accepts 'takes two refunds of one payment' "$back ('$(uuid 21)', '$(uuid 1)', 42, 2000), ('$(uuid 22)', '$(uuid 1)', 42, 3000)"
returns 'a refund starts as CREATED' 'CREATED' "SELECT state FROM refund WHERE refund_id = '$(uuid 21)'"
refuses 'refuses a refund of 0' 23514 "$back ('$(uuid 23)', '$(uuid 1)', 42, 0)"
refuses 'refuses a refund of a payment that does not exist' 23503 "$back ('$(uuid 23)', '$(uuid 9)', 42, 2000)"
refuses 'refuses a DECLINED refund without a reason' 23514 "UPDATE refund SET state = 'DECLINED' WHERE refund_id = '$(uuid 21)'"
refuses 'refuses a refund that is CAPTURED, because that is a word for payments' 23514 \
  "UPDATE refund SET state = 'CAPTURED' WHERE refund_id = '$(uuid 21)'"

try="INSERT INTO payment_attempt (attempt_ref, payment_id, refund_id, merchant_id, kind, processor) VALUES"
accepts 'takes the charge' "$try ('$(uuid 101)', '$(uuid 1)', NULL, 42, 'CHARGE', 'psp-a')"
returns 'an attempt starts as ATTEMPTING' 'ATTEMPTING' "SELECT state FROM payment_attempt"
for state in ATTEMPTING UNKNOWN SUCCEEDED; do
  given "UPDATE payment_attempt SET state = '$state'"
  refuses "S1-one-live-charge: refuses a second charge while the first is $state" 23505 \
    "$try ('$(uuid 102)', '$(uuid 1)', NULL, 42, 'CHARGE', 'psp-b')"
done
accepts 'refunds are not charges: two of them are fine' \
  "$try ('$(uuid 121)', '$(uuid 1)', '$(uuid 21)', 42, 'REFUND', 'psp-a'), ('$(uuid 122)', '$(uuid 1)', '$(uuid 22)', 42, 'REFUND', 'psp-a')"
accepts 'another payment has its own charge' "$try ('$(uuid 201)', '$(uuid 2)', NULL, 42, 'CHARGE', 'psp-a')"
given "UPDATE payment_attempt SET state = 'NOT_SENT' WHERE attempt_ref = '$(uuid 201)'"
accepts 'and may be charged again if the first call was NOT_SENT' "$try ('$(uuid 202)', '$(uuid 2)', NULL, 42, 'CHARGE', 'psp-b')"
refuses 'refuses a refund attempt that does not say which refund' 23514 "$try ('$(uuid 103)', '$(uuid 1)', NULL, 42, 'REFUND', 'psp-a')"
refuses 'refuses a charge that names a refund' 23514 \
  "INSERT INTO payment_attempt (attempt_ref, payment_id, refund_id, merchant_id, kind, processor, state)
   VALUES ('$(uuid 103)', '$(uuid 1)', '$(uuid 21)', 42, 'CHARGE', 'psp-a', 'DECLINED')"
refuses 'refuses an attempt without a payment' 23503 "$try ('$(uuid 103)', '$(uuid 9)', NULL, 42, 'CHARGE', 'psp-a')"

if written sql/q3_capture.sql; then
  given "INSERT INTO payment (payment_id, merchant_id, amount_minor, currency, state, decline_reason, created_at, updated_at)
         SELECT id::uuid, 42, 500, 'USD', state, reason, now() - interval '1 hour', now() - interval '1 hour'
         FROM (VALUES ('$(uuid 31)', 'CREATED', NULL), ('$(uuid 32)', 'UNKNOWN', NULL), ('$(uuid 33)', 'DECLINED', 'NOT_SENT')) AS p(id, state, reason)"
  capture=$(cat sql/q3_capture.sql)
  for id in 31 32 33; do accepts "q3 runs for payment $id" "$capture" -v payment_id="$(uuid $id)"; done
  now="SELECT state || ', version ' || version || CASE WHEN updated_at > created_at THEN ', updated' ELSE '' END FROM payment WHERE payment_id ="
  returns 'q3 captures a CREATED payment' 'CAPTURED, version 2, updated' "$now '$(uuid 31)'"
  returns 'q3 captures an UNKNOWN payment' 'CAPTURED, version 2, updated' "$now '$(uuid 32)'"
  returns 'q3 leaves a DECLINED payment alone' 'DECLINED, version 1' "$now '$(uuid 33)'"
  given "UPDATE payment SET updated_at = created_at WHERE payment_id = '$(uuid 31)'"
  accepts 'q3 runs a second time' "$capture" -v payment_id="$(uuid 31)"
  returns 'and changes nothing: somebody was faster' 'CAPTURED, version 2' "$now '$(uuid 31)'"
  returns 'q3 touches no other payment' '2' "SELECT count(*) FROM payment WHERE state = 'CAPTURED'"
fi
