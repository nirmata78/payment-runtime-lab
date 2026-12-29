needs journal_txn journal_entry

given "INSERT INTO account (merchant_id, type, currency) VALUES (42, 'MERCHANT_PAYABLE', 'EUR') ON CONFLICT DO NOTHING"
clearing=$(account USD PSP_CLEARING psp-a)
payable=$(account USD MERCHANT_PAYABLE)
fee=$(account USD FEE_REVENUE)
euro=$(account EUR MERCHANT_PAYABLE)

# post <attempt> "(account, minor), …": one envelope with its slips, committed at the end
post() {
  echo "BEGIN;
  INSERT INTO journal_txn (attempt_ref, merchant_id, kind) VALUES ('$(uuid "$1")', 42, 'CAPTURE');
  ${2:+INSERT INTO journal_entry (txn_id, account_id, merchant_id, signed_minor)
  SELECT txn_id, account_id, 42, minor FROM journal_txn, (VALUES $2) AS e(account_id, minor) WHERE attempt_ref = '$(uuid "$1")';}
  COMMIT;"
}

echo 'The rights of the service'
sale="INSERT INTO payment (payment_id, merchant_id, amount_minor, currency) SELECT ('00000000-0000-7000-8000-' || lpad(n::text, 12, '0'))::uuid"
AS=app accepts 'the service writes payments' "$sale, 42, 10000, 'USD' FROM generate_series(1, 9) n"
AS=app accepts 'the service writes attempts' \
  "INSERT INTO payment_attempt (attempt_ref, payment_id, merchant_id, kind, processor, state)
   SELECT ('00000000-0000-7000-8000-' || lpad((100 + n)::text, 12, '0'))::uuid, ('00000000-0000-7000-8000-' || lpad(n::text, 12, '0'))::uuid,
          42, 'CHARGE', 'psp-a', 'SUCCEEDED' FROM generate_series(1, 9) n"
AS=app accepts 'the service writes refunds' \
  "INSERT INTO refund (refund_id, payment_id, merchant_id, amount_minor) VALUES ('$(uuid 21)', '$(uuid 1)', 42, 2000)"
AS=app accepts 'the service moves all three on' \
  "UPDATE payment SET state = 'CAPTURED', version = version + 1; UPDATE payment_attempt SET resolved_at = now(); UPDATE refund SET state = 'UNKNOWN'"
AS=app accepts 'the service reads merchants and accounts' "SELECT count(*) FROM merchant JOIN account USING (merchant_id)"
AS=app refuses 'the service cannot change a fee' 42501 "UPDATE merchant SET fee_bps = 0"
AS=app refuses 'the service cannot delete a payment' 42501 "DELETE FROM payment WHERE payment_id = '$(uuid 9)'"

echo 'S2-ledger-always-balances'
AS=app accepts 'takes a balanced capture' "$(post 101 "($clearing, 10000), ($payable, -9700), ($fee, -300)")"
one="INSERT INTO journal_entry (txn_id, account_id, merchant_id, signed_minor) SELECT txn_id"
last="FROM journal_txn WHERE attempt_ref = '$(uuid 107)'"
AS=app accepts 'takes one that is written slip by slip, because only the commit counts' \
  "BEGIN;
   INSERT INTO journal_txn (attempt_ref, merchant_id, kind) VALUES ('$(uuid 107)', 42, 'CAPTURE');
   $one, $clearing, 42, 10000 $last;
   $one, $payable, 42, -9700 $last;
   $one, $fee, 42, -300 $last;
   COMMIT;"
AS=app refuses 'refuses one that is a cent short' trigger "$(post 102 "($clearing, 10000), ($payable, -9700), ($fee, -299)")"
AS=app refuses 'refuses a single slip' trigger "$(post 103 "($clearing, 10000)")"
AS=app refuses 'refuses two currencies, even if the sum is 0' trigger "$(post 104 "($clearing, 10000), ($euro, -10000)")"
AS=app refuses 'refuses an empty envelope' trigger "$(post 105 '')"
AS=app refuses 'refuses one more slip in an old envelope' trigger \
  "INSERT INTO journal_entry (txn_id, account_id, merchant_id, signed_minor)
   SELECT txn_id, $payable, 42, -1 FROM journal_txn WHERE attempt_ref = '$(uuid 101)'"
returns 'a refused transaction leaves nothing behind' '2 envelopes, 6 slips' \
  "SELECT (SELECT count(*) FROM journal_txn) || ' envelopes, ' || (SELECT count(*) FROM journal_entry) || ' slips'"

echo 'S2-journal-append-only'
for role in app owner; do
  who='the service' code=42501
  [ "$role" = app ] || { who='the owner' code=trigger; }
  AS=$role refuses "$who cannot change a slip" $code "UPDATE journal_entry SET signed_minor = signed_minor + 1"
  AS=$role refuses "$who cannot delete a slip" $code "DELETE FROM journal_entry"
  AS=$role refuses "$who cannot empty the table of slips" $code "TRUNCATE journal_entry"
  AS=$role refuses "$who cannot change an envelope" $code "UPDATE journal_txn SET kind = 'REFUND'"
  AS=$role refuses "$who cannot delete an envelope" $code "DELETE FROM journal_txn"
  AS=$role refuses "$who cannot empty both tables" $code "TRUNCATE journal_txn, journal_entry"
done

if written sql/q5_audit.sql optional; then
  audit="SELECT string_agg(right(attempt_ref::text, 3), ' ' ORDER BY attempt_ref) FROM ($(query sql/q5_audit.sql)) q JOIN journal_txn USING (txn_id)"
  returns 'q5 finds nothing in a healthy journal' '' "$audit"
  given "ALTER TABLE journal_txn DISABLE TRIGGER USER; ALTER TABLE journal_entry DISABLE TRIGGER USER;
         $(post 102 "($clearing, 10000), ($payable, -9700), ($fee, -299)") $(post 103 "($clearing, 10000)")
         $(post 104 "($clearing, 10000), ($euro, -10000)") $(post 105 '') $(post 106 "($clearing, 10000), ($payable, -10000)")
         ALTER TABLE journal_txn ENABLE TRIGGER USER; ALTER TABLE journal_entry ENABLE TRIGGER USER"
  returns 'q5 finds the four broken ones: a cent short, a single slip, two currencies, empty' '102 103 104 105' "$audit"
fi
