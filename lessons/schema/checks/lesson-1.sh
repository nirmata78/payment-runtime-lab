needs payment

columns payment <<'END'
payment_id uuid
amount_minor bigint
currency text
state text
created_at timestamptz
updated_at timestamptz
END
columns_first

new="INSERT INTO payment (payment_id, amount_minor, currency) VALUES"
accepts 'takes a payment of $100.00' "$new ('$(uuid 1)', 10000, 'USD')"
returns 'a new payment starts as CREATED' 'CREATED' "SELECT state FROM payment"
refuses 'refuses a second payment with the same ID' 23505 "$new ('$(uuid 1)', 500, 'USD')"
refuses 'refuses a payment without an ID' 23502 "$new (NULL, 500, 'USD')"

accepts 'takes the smallest and the largest amount' "$new ('$(uuid 2)', 1, 'USD'), ('$(uuid 3)', 999999999999, 'USD')"
refuses 'refuses an amount of 0' 23514 "$new ('$(uuid 4)', 0, 'USD')"
refuses 'refuses an amount below 0' 23514 "$new ('$(uuid 4)', -5000, 'USD')"
refuses 'refuses an amount above the maximum' 23514 "$new ('$(uuid 4)', 1000000000000, 'USD')"
refuses 'refuses a payment without an amount' 23502 "$new ('$(uuid 4)', NULL, 'USD')"

refuses 'refuses the currency usd' 23514 "$new ('$(uuid 4)', 500, 'usd')"
refuses 'refuses the currency US' 23514 "$new ('$(uuid 4)', 500, 'US')"
refuses 'refuses the currency USDT' 23514 "$new ('$(uuid 4)', 500, 'USDT')"
refuses 'refuses a payment without a currency' 23502 "$new ('$(uuid 4)', 500, NULL)"

accepts 'knows the five states' \
  "INSERT INTO payment (payment_id, amount_minor, currency, state)
   VALUES ('$(uuid 11)', 500, 'EUR', 'CREATED'), ('$(uuid 12)', 500, 'EUR', 'UNKNOWN'), ('$(uuid 13)', 500, 'EUR', 'CAPTURED'),
          ('$(uuid 14)', 500, 'EUR', 'DECLINED'), ('$(uuid 15)', 500, 'EUR', 'REFUNDED')"
refuses 'refuses a sixth one' 23514 "UPDATE payment SET state = 'PAID' WHERE payment_id = '$(uuid 1)'"
refuses 'refuses a payment without a state' 23502 "UPDATE payment SET state = NULL WHERE payment_id = '$(uuid 1)'"

if written sql/q1_unfinished.sql; then
  given "TRUNCATE payment;
         INSERT INTO payment (payment_id, amount_minor, currency, state, created_at)
         VALUES ('$(uuid 1)', 500, 'USD', 'UNKNOWN',  '2027-01-04 10:00+00'), ('$(uuid 2)', 500, 'USD', 'CAPTURED', '2027-01-04 08:00+00'),
                ('$(uuid 3)', 500, 'USD', 'DECLINED', '2027-01-04 07:00+00'), ('$(uuid 4)', 500, 'USD', 'REFUNDED', '2027-01-04 06:00+00'),
                ('$(uuid 5)', 500, 'USD', 'CREATED',  '2027-01-04 09:00+00')"
  returns 'q1 finds the CREATED and the UNKNOWN payment, the oldest first' '5 CREATED, 1 UNKNOWN' \
    "SELECT string_agg(right(payment_id::text, 1) || ' ' || state, ', ') FROM ($(query sql/q1_unfinished.sql)) q"
fi
