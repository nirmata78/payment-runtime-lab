needs journal_txn journal_entry

columns journal_txn <<'END'
txn_id bigint
attempt_ref uuid
merchant_id bigint
kind text
created_at timestamptz
END
columns journal_entry <<'END'
entry_id bigint
txn_id bigint
account_id bigint
merchant_id bigint
signed_minor bigint
END
columns_first

clearing=$(account USD PSP_CLEARING psp-a)
payable=$(account USD MERCHANT_PAYABLE)
fee=$(account USD FEE_REVENUE)

given "INSERT INTO payment (payment_id, merchant_id, amount_minor, currency, state)
       VALUES ('$(uuid 1)', 42, 10000, 'USD', 'CAPTURED'), ('$(uuid 2)', 42, 999, 'USD', 'CAPTURED'), ('$(uuid 3)', 42, 33, 'USD', 'CAPTURED');
       INSERT INTO refund (refund_id, payment_id, merchant_id, amount_minor, state) VALUES ('$(uuid 21)', '$(uuid 1)', 42, 2000, 'SUCCEEDED');
       INSERT INTO payment_attempt (attempt_ref, payment_id, refund_id, merchant_id, kind, processor, state)
       VALUES ('$(uuid 101)', '$(uuid 1)', NULL, 42, 'CHARGE', 'psp-a', 'SUCCEEDED'), ('$(uuid 102)', '$(uuid 2)', NULL, 42, 'CHARGE', 'psp-b', 'SUCCEEDED'),
              ('$(uuid 103)', '$(uuid 3)', NULL, 42, 'CHARGE', 'psp-a', 'SUCCEEDED'), ('$(uuid 121)', '$(uuid 1)', '$(uuid 21)', 42, 'REFUND', 'psp-a', 'SUCCEEDED')"

envelope="INSERT INTO journal_txn (attempt_ref, merchant_id, kind) VALUES"
accepts 'takes an envelope for the capture of the lamp' "$envelope ('$(uuid 101)', 42, 'CAPTURE')"
refuses 'refuses a second envelope for the same attempt' 23505 "$envelope ('$(uuid 101)', 42, 'CAPTURE')"
refuses 'refuses an envelope for an attempt that does not exist' 23503 "$envelope ('$(uuid 999)', 42, 'CAPTURE')"
refuses 'refuses an envelope of an unknown kind' 23514 "$envelope ('$(uuid 121)', 42, 'GIFT')"

txn=$(run "SELECT txn_id FROM journal_txn LIMIT 1")
entry="INSERT INTO journal_entry (txn_id, account_id, merchant_id, signed_minor) VALUES"
accepts 'takes its three slips: +10000, -9700 and -300' \
  "$entry ($txn, $clearing, 42, 10000), ($txn, $payable, 42, -9700), ($txn, $fee, 42, -300)"
refuses 'refuses a slip of 0' 23514 "$entry ($txn, $fee, 42, 0)"
refuses 'refuses a slip without an envelope' 23503 "$entry (999999, $fee, 42, -300)"
refuses 'refuses a slip on an account that does not exist' 23503 "$entry ($txn, 999999, 42, -300)"

if written sql/q4_balances.sql; then
  given "WITH t AS ($envelope ('$(uuid 121)', 42, 'REFUND') RETURNING txn_id)
         INSERT INTO journal_entry (txn_id, account_id, merchant_id, signed_minor)
         SELECT txn_id, account_id, 42, minor FROM t, (VALUES ($clearing, -2000), ($payable, 2000)) AS e(account_id, minor)"
  balances=$(query sql/q4_balances.sql)
  returns 'q4 shows the four balances after a capture of $100 and a refund of $20' \
    'FEE_REVENUE -300, MERCHANT_PAYABLE -7700, PSP_CLEARING psp-a 8000, PSP_CLEARING psp-b 0' \
    "SELECT string_agg(concat_ws(' ', type, processor, balance_minor), ', ' ORDER BY type, processor) FROM ($balances) q
     WHERE currency = 'USD'" -v merchant_id=42
  returns 'q4 returns whole cents: a bigint' 'bigint' "SELECT DISTINCT pg_typeof(balance_minor) FROM ($balances) q" -v merchant_id=42
fi

if written sql/q4_post_capture.sql optional; then
  given "DELETE FROM journal_entry; DELETE FROM journal_txn; UPDATE merchant SET fee_bps = 300 WHERE merchant_id = 42"
  posting=$(cat sql/q4_post_capture.sql)
  entries="SELECT string_agg(concat_ws(' ', type, processor, signed_minor), ', ' ORDER BY type, processor)
           FROM journal_entry JOIN account USING (account_id) JOIN journal_txn USING (txn_id) WHERE kind = 'CAPTURE' AND attempt_ref ="
  for ref in 101 102 103; do accepts "q4_post_capture runs for attempt $ref" "$posting" -v attempt_ref="$(uuid $ref)"; done
  returns 'it splits $100.00 into 9700 and 300' 'FEE_REVENUE -300, MERCHANT_PAYABLE -9700, PSP_CLEARING psp-a 10000' "$entries '$(uuid 101)'"
  returns 'it rounds the fee of $9.99 down, and uses the account of psp-b' \
    'FEE_REVENUE -29, MERCHANT_PAYABLE -970, PSP_CLEARING psp-b 999' "$entries '$(uuid 102)'"
  returns 'it writes no fee slip when the fee is 0' 'MERCHANT_PAYABLE -33, PSP_CLEARING psp-a 33' "$entries '$(uuid 103)'"
fi
