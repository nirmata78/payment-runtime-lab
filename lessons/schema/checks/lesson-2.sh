needs merchant account

columns merchant <<'END'
merchant_id bigint
fee_bps integer
webhook_url text
webhook_secret text
END
columns account <<'END'
account_id bigint
merchant_id bigint
type text
currency text
processor text?
END
columns payment <<'END'
payment_id uuid
merchant_id bigint
amount_minor bigint
currency text
state text
created_at timestamptz
updated_at timestamptz
END
columns_first

returns 'merchant 42 is there, with a fee of 3 %' '300' "SELECT fee_bps FROM merchant WHERE merchant_id = 42"
returns 'merchant 42 has its four accounts in USD' 'FEE_REVENUE, MERCHANT_PAYABLE, PSP_CLEARING psp-a, PSP_CLEARING psp-b' \
  "SELECT string_agg(concat_ws(' ', type, processor), ', ' ORDER BY type, processor) FROM account WHERE merchant_id = 42 AND currency = 'USD'"

shop="INSERT INTO merchant (fee_bps, webhook_url, webhook_secret)"
accepts 'finds free IDs for 50 more merchants' "$shop SELECT 250, 'http://localhost/hook', 'test' FROM generate_series(1, 50)"
accepts 'and for their accounts' \
  "INSERT INTO account (merchant_id, type, currency)
   SELECT merchant_id, 'MERCHANT_PAYABLE', 'JPY' FROM merchant WHERE merchant_id NOT IN (SELECT merchant_id FROM account)"
refuses 'refuses a fee below 0' 23514 "$shop VALUES (-1, 'http://localhost/hook', 'test')"
refuses 'refuses a fee above 100 %' 23514 "$shop VALUES (10001, 'http://localhost/hook', 'test')"
refuses 'refuses a merchant without a webhook address' 23502 "$shop VALUES (300, NULL, 'test')"

box="INSERT INTO account (merchant_id, type, currency, processor) VALUES"
refuses 'refuses an account for a merchant who does not exist' 23503 "$box (999999, 'FEE_REVENUE', 'USD', NULL)"
refuses 'refuses an account of an unknown type' 23514 "$box (42, 'CASH', 'CHF', NULL)"
refuses 'refuses an account in the currency usd' 23514 "$box (42, 'FEE_REVENUE', 'usd', NULL)"
refuses 'refuses a clearing account that does not say which PSP' 23514 "$box (42, 'PSP_CLEARING', 'CHF', NULL)"
refuses 'refuses a fee account that names a PSP' 23514 "$box (42, 'FEE_REVENUE', 'CHF', 'psp-a')"
refuses 'refuses a second clearing account for psp-a in USD' 23505 "$box (42, 'PSP_CLEARING', 'USD', 'psp-a')"
refuses 'refuses a second fee account in USD' 23505 "$box (42, 'FEE_REVENUE', 'USD', NULL)"
refuses 'keeps a merchant who still has accounts' 23503 "DELETE FROM merchant WHERE merchant_id = 42"

sale="INSERT INTO payment (payment_id, merchant_id, amount_minor, currency) VALUES"
accepts 'takes a payment for merchant 42' "$sale ('$(uuid 1)', 42, 10000, 'USD')"
refuses 'refuses a payment for nobody' 23502 "$sale ('$(uuid 2)', NULL, 10000, 'USD')"
refuses 'refuses a payment for a merchant who does not exist' 23503 "$sale ('$(uuid 2)', 999999, 10000, 'USD')"

if written sql/q2_accounts.sql; then
  given "INSERT INTO merchant (merchant_id, fee_bps, webhook_url, webhook_secret) OVERRIDING SYSTEM VALUE
         VALUES (9001, 300, 'http://localhost/hook', 'test'), (9002, 300, 'http://localhost/hook', 'test');
         INSERT INTO account (merchant_id, type, currency, processor)
         VALUES (9001, 'FEE_REVENUE', 'USD', NULL), (9001, 'FEE_REVENUE', 'EUR', NULL), (9001, 'PSP_CLEARING', 'USD', 'psp-b')"
  returns 'q2 counts 3 accounts for one merchant and 0 for the other' '9001: 3, 9002: 0' \
    "SELECT string_agg(merchant_id || ': ' || accounts, ', ' ORDER BY merchant_id) FROM ($(query sql/q2_accounts.sql)) q
     WHERE merchant_id IN (9001, 9002)"
fi
