needs recon_break

columns recon_break <<'END'
break_id bigint
processor text
settlement_date date
attempt_ref uuid
break_type text
ledger_minor bigint?
psp_minor bigint?
owner text
status text
sla_due_at timestamptz
created_at timestamptz
END
columns_first

break="INSERT INTO recon_break (processor, settlement_date, attempt_ref, break_type, ledger_minor, psp_minor, owner, sla_due_at)
   VALUES ('psp-a', '2027-01-04', '$(uuid 999)'"
rest="'finance', now() + interval '1 day')"
AS=app accepts 'the service writes a break for a reference that we have never seen' "$break, 'MISSING_IN_LEDGER', NULL, 1500, $rest"
returns 'a break starts as OPEN' 'OPEN' "SELECT status FROM recon_break"
AS=app refuses 'the same break of the same day is refused the second time' 23505 "$break, 'MISSING_IN_LEDGER', NULL, 1500, $rest"
AS=app accepts 'so a second run can skip it' "$break, 'MISSING_IN_LEDGER', NULL, 1500, $rest ON CONFLICT DO NOTHING"
AS=app accepts 'one reference can have two kinds of break' "$break, 'DUPLICATE_AT_PSP', NULL, 3000, $rest"
returns 'there are two breaks now' '2' "SELECT count(*) FROM recon_break"
refuses 'refuses a fifth kind' 23514 "$break, 'BAD_LUCK', NULL, 1500, $rest"
refuses 'refuses a break without any amount' 23514 "$break, 'AMOUNT_DIFF', NULL, NULL, $rest"
AS=app accepts 'the service resolves a break' "UPDATE recon_break SET status = 'RESOLVED' WHERE break_type = 'MISSING_IN_LEDGER'"
refuses 'refuses an unknown status' 23514 "UPDATE recon_break SET status = 'LOST'"
AS=app refuses 'the service cannot delete a break' 42501 "DELETE FROM recon_break"

if written sql/q7_compare.sql; then
  given "INSERT INTO payment (payment_id, merchant_id, amount_minor, currency)
         SELECT ('00000000-0000-7000-8000-' || lpad(n::text, 12, '0'))::uuid, 42, 1000 * n, 'USD' FROM generate_series(1, 9) n;
         INSERT INTO refund (refund_id, payment_id, merchant_id, amount_minor) VALUES ('$(uuid 21)', '$(uuid 1)', 42, 200);
         INSERT INTO payment_attempt (attempt_ref, payment_id, refund_id, merchant_id, kind, processor, state)
         VALUES ('$(uuid 101)', '$(uuid 1)', NULL, 42, 'CHARGE', 'psp-a', 'SUCCEEDED'), ('$(uuid 102)', '$(uuid 2)', NULL, 42, 'CHARGE', 'psp-a', 'SUCCEEDED'),
                ('$(uuid 103)', '$(uuid 3)', NULL, 42, 'CHARGE', 'psp-a', 'SUCCEEDED'), ('$(uuid 104)', '$(uuid 4)', NULL, 42, 'CHARGE', 'psp-a', 'SUCCEEDED'),
                ('$(uuid 105)', '$(uuid 5)', NULL, 42, 'CHARGE', 'psp-a', 'DECLINED'),  ('$(uuid 106)', '$(uuid 6)', NULL, 42, 'CHARGE', 'psp-a', 'NOT_SENT'),
                ('$(uuid 107)', '$(uuid 7)', NULL, 42, 'CHARGE', 'psp-b', 'SUCCEEDED'), ('$(uuid 108)', '$(uuid 8)', NULL, 42, 'CHARGE', 'psp-a', 'SUCCEEDED'),
                ('$(uuid 121)', '$(uuid 1)', '$(uuid 21)', 42, 'REFUND', 'psp-a', 'SUCCEEDED')"
  file="CREATE TEMP TABLE settlement_line (attempt_ref uuid, kind text, amount_minor bigint, currency text);
        INSERT INTO settlement_line VALUES ('$(uuid 101)', 'charge', 1000, 'USD'), ('$(uuid 121)', 'refund', 200, 'USD'),
          ('$(uuid 103)', 'charge', 2999, 'USD'), ('$(uuid 104)', 'charge', 4000, 'USD'), ('$(uuid 104)', 'charge', 4000, 'USD'),
          ('$(uuid 106)', 'charge', 6000, 'USD'), ('$(uuid 108)', 'charge', 8000, 'EUR'), ('$(uuid 999)', 'charge', 1500, 'USD');"
  compare=$(query sql/q7_compare.sql)
  kind() { # kind <what> <attempt> <expected>
    AS=app returns "$1" "$3" "$file SELECT break_type FROM ($compare) q WHERE attempt_ref = '$(uuid "$2")'"
  }
  kind 'q7 says nothing about a charge that matches' 101 ''
  kind 'or a refund that matches' 121 ''
  kind 'or a DECLINED charge that is not in the file' 105 ''
  kind 'or a charge at psp-b, because this is the file of psp-a' 107 ''
  kind 'q7 finds a charge that the file does not have' 102 MISSING_AT_PSP
  kind 'q7 finds a line that we have never heard of' 999 MISSING_IN_LEDGER
  kind 'q7 finds a charge that we believed was NOT_SENT' 106 MISSING_IN_LEDGER
  kind 'q7 finds an amount that is a cent off' 103 AMOUNT_DIFF
  kind 'q7 finds the right amount in the wrong currency' 108 AMOUNT_DIFF
  kind 'q7 finds a charge that the file has twice, and reports it once' 104 DUPLICATE_AT_PSP
  amounts() { # amounts <what> <attempt> <expected>
    AS=app returns "$1" "$3" "$file SELECT concat_ws(' ', coalesce(ledger_minor::text, 'none'), coalesce(psp_minor::text, 'none'))
      FROM ($compare) q WHERE attempt_ref = '$(uuid "$2")'"
  }
  amounts 'q7 shows both amounts' 103 '3000 2999'
  amounts 'it leaves the amount of the PSP empty if the file does not have the charge' 102 '2000 none'
  amounts 'it leaves our amount empty if we have never heard of the charge' 999 'none 1500'
  amounts 'or if the attempt did not succeed, because then our books do not have it' 106 'none 6000'
  amounts 'it adds up the lines of a duplicate' 104 '4000 8000'
fi
