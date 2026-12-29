# Lesson 5: Rules that hold at the commit

Watch `videos/lesson-5.mp4` first, then do the three steps below.

A new version of the service writes a fee of 299 cents instead of 300. Every single row looks fine, but the envelope is a
cent short. Today PostgreSQL learns to refuse it. And nobody will be able to change the journal afterwards: not the
service, and not even you.

## In short

- Take the smallest tool that can see enough:

  | The rule is about | The tool |
  |---|---|
  | one value | `NOT NULL`, `CHECK` |
  | one row | `CHECK` |
  | all rows of a table | `UNIQUE`, partial unique index |
  | two tables | `REFERENCES` |
  | a whole transaction | A trigger that runs at the commit |

- `DEFERRABLE INITIALLY DEFERRED` means "not now, at the commit". Only then is the envelope finished.
- A trigger only wakes up if somebody touches its table. So a trigger on the slips never sees an empty envelope.
- The service gets only the rights that it needs. What it may not do, a bug in it can't do either.
- The owner of a table may do everything, so a trigger protects the journal from the owner's mistakes.
- `TRUNCATE` doesn't look at rows. A trigger `FOR EACH ROW` never notices it.

## The drawing

![After the first and the second slip the sum isn't 0 yet. A check after every row refuses a good capture. A check at the commit sees the finished envelope.](diagrams/at-commit.svg)

There are no new tables today.

## Step 1 · On paper

Which tool can check each of these rules?

1. A refund belongs to a payment that exists.
2. Refunds never go above the amount of the payment.
3. No account exists twice.
4. All slips of an envelope have the same currency.
5. The fee is right.

<details>
<summary>Answer</summary>

| Rule | Tool |
|---|---|
| A refund belongs to a payment. | A foreign key |
| Refunds stay below the amount. | A `CHECK`, because both numbers are in the same row: `refunded_minor` and `amount_minor` |
| No account exists twice. | `UNIQUE NULLS NOT DISTINCT` |
| One envelope, one currency | A trigger at the commit. It has to look at several rows and at their accounts. |
| The fee is right. | **None of them.** +10000, −9600 and −400 add up to zero as well. |

The last one is the important one. Zero means that nothing got lost. It doesn't mean that everything is right. Whether the
fee is 3 % is a matter for the service and its tests.

</details>

## Step 2 · Protect the books: `sql/5_ledger_rules.sql`

One file, three jobs.

**1. Every envelope balances, or it doesn't get in.** At the commit, PostgreSQL refuses an envelope that

- doesn't add up to 0,
- has fewer than two slips,
- mixes two currencies, even if the sum is 0,
- is empty.

**2. The journal only grows.** `UPDATE`, `DELETE` and `TRUNCATE` are refused on `journal_txn` and on `journal_entry`, for
the service and for the owner.

**3. The service gets its rights.** It connects as `ledger_java_app`. That role exists already, and so far it may do
nothing at all.

| Tables | Read | Insert | Update | Delete |
|---|---|---|---|---|
| `merchant`, `account` | yes | | | |
| `payment`, `refund`, `payment_attempt` | yes | yes | yes | |
| `journal_txn`, `journal_entry` | yes | yes | | |

<details>
<summary>Hint: a function that looks at a group of rows</summary>

This is the one from the video: a party of three needs three seats.

```sql
CREATE FUNCTION check_party() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  IF (SELECT count(*) FROM party_seat WHERE party_id = NEW.party_id)
  <> (SELECT people FROM party WHERE party_id = NEW.party_id) THEN
    RAISE EXCEPTION 'party %: wrong number of seats', NEW.party_id;
  END IF;
  RETURN NULL;
END $$;

CREATE CONSTRAINT TRIGGER party_is_seated
AFTER INSERT ON party_seat
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION check_party();
```

You need three numbers about the slips of one envelope. `SELECT … INTO` puts them into variables:

```sql
CREATE FUNCTION check_shelf() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
  legs  integer;
  total bigint;
BEGIN
  SELECT count(*), sum(boxes) INTO legs, total
  FROM stock_leg WHERE move_id = NEW.move_id;
  RAISE NOTICE 'move %: % legs, % boxes', NEW.move_id, legs, total;
  RETURN NULL;
END $$;
```

</details>

<details>
<summary>Hint: where is the currency?</summary>

Look at the drawing of lesson 4. A slip has no currency. Who knows it? And how do you count **different** values?

</details>

<details>
<summary>Hint: the check says "refuses an empty envelope", but mine accepts it</summary>

Which table did somebody touch, and which one didn't they? A second trigger can use the same function, as long as both
tables have the column that it asks for.

One more trap: the sum of no rows is NULL. What does `IF` do with NULL?

</details>

<details>
<summary>Hint: a table that only grows</summary>

```sql
CREATE FUNCTION refuse_change() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION '% on % is not allowed', TG_OP, TG_TABLE_NAME;
END $$;

CREATE TRIGGER door_log_only_grows
BEFORE UPDATE OR DELETE OR TRUNCATE ON door_log
FOR EACH STATEMENT EXECUTE FUNCTION refuse_change();
```

</details>

<details>
<summary>Hint: the rights</summary>

```sql
GRANT SELECT, INSERT ON door_log TO cinema_app;
```

- `permission denied for table account`: your trigger function reads that table with the rights of the one who inserts.
- `permission denied for sequence`: you used `bigserial` for an ID. An identity column doesn't need a right of its own.

</details>

## Optional · Be the auditor: `sql/q5_audit.sql`

One query that lists every broken envelope, as if there were no triggers. Column: `txn_id`. An owner can switch a trigger
off, and this query finds what got in.

The check does exactly that. It switches your triggers off and plants four envelopes: a cent short, a single slip, two
currencies, and an empty one.

<details>
<summary>Hint: the empty envelope is missing</summary>

If you start from the slips, you never see an envelope that has none. Where do you start instead, and which join do you
need? Then look at every condition once more: what is its answer when there is no slip?

</details>

## Check it

```bash
./practice.sh check 5
```

The lines are grouped under `S2-ledger-always-balances` and `S2-journal-append-only`. These are the other two acceptance
criteria of [issue #6](https://github.com/nirmata78/payment-runtime-lab/issues/6).

Look at the same tables with the eyes of the service, too: `./practice.sh psql app`, then try to delete something.

## In the project

- [Architecture §6](../../docs/architecture.md#6-data-model) lists the rules that the database enforces.
- The append-only journal is [hard rule 2](../../AGENTS.md#hard-rules).
- PostgreSQL runs a constraint trigger once for every row, so an envelope with three slips is checked four times. This
  costs time, and the benchmark of M3 includes it.

Next: [Lesson 6 · Asked twice, charged once](lesson-6.md)
