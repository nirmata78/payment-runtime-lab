# Lesson 7: The other side's books

Watch `videos/lesson-7.mp4` first, then do the three steps below.

Every night, the PSP sends a file with every charge and every refund that it knows. We have a list, too. Both add up to
$70, to the cent. And still, one customer paid for a lamp that will never be sent, and we wait for money that will never
come.

## In short

- Never compare totals. Two mistakes can hide each other. Compare line by line, by `attempt_ref`.
- A difference is a task. It has a kind, an owner and a day when it's due.
- `FULL JOIN` keeps what is only on one side. `IS DISTINCT FROM` treats NULL as a value like any other.
- Choose and fold your rows **before** the join.
- PostgreSQL makes an index for every primary key and every unique rule, but not for a foreign key.
- Every rule needs a reason. If you leave one out, that needs a reason, too.

## The drawing

![recon_break has a processor, a settlement date, an attempt_ref, a break type, two optional amounts, an owner, a status and a due time. A dashed line leads to payment_attempt.](diagrams/erd-7.svg)

The line is dashed because `attempt_ref` is **not** a foreign key. The PSP may report a reference that we have never seen,
and that is exactly the break that we must not lose.

## Step 1 · On paper

Take a white sheet and draw the ten tables and their lines. Only the names, no columns, and without looking. If you can't
explain a line, go back to its lesson.

<details>
<summary>Compare it with the map</summary>

![All ten tables with their lines](diagrams/map-all.svg)

The lines from `merchant` to the rest are left out, because every row of a merchant has a `merchant_id`. `recon_break` is
the exception: a line of the PSP's file doesn't name a merchant.

</details>

## Step 2 · The last table: `sql/7_recon.sql`

| Column | Rule |
|---|---|
| `processor`, `settlement_date` | Which file it was |
| `attempt_ref` | The reference in the file. We may not know it. |
| `break_type` | `MISSING_AT_PSP`, `MISSING_IN_LEDGER`, `AMOUNT_DIFF` or `DUPLICATE_AT_PSP` |
| `ledger_minor`, `psp_minor` | Our amount, and the amount in the file. One of them may be missing, but never both. |
| `owner` | Who takes care of it |
| `status` | `OPEN` or `RESOLVED`. Starts as `OPEN`. |
| `sla_due_at` | Until when |
| `created_at` | As always |

The same difference is written down only once: the same PSP, day, attempt and type. So the comparison can run twice.
PostgreSQL gives out the `break_id`.

`ledger_java_app` reads, inserts and updates breaks, but never deletes one.

You have used every tool that this table needs, so there is no hint. Look at `account` in lesson 2 if you are stuck.

## Step 3 · The big query: `sql/q7_compare.sql`

Compare our attempts at `psp-a` with its file, and return only the differences. Columns: `attempt_ref`, `break_type`,
`ledger_minor`, `psp_minor`.

| The file has | Our attempt | Result |
|---|---|---|
| one line, with the same amount and currency | `SUCCEEDED` | Nothing. It's fine. |
| one line, with another amount or currency | `SUCCEEDED` | `AMOUNT_DIFF` |
| one line | `DECLINED`, `NOT_SENT`, or we have never heard of it | `MISSING_IN_LEDGER` |
| two lines or more | any | `DUPLICATE_AT_PSP`, but only once |
| no line | `SUCCEEDED` | `MISSING_AT_PSP` |
| no line | `DECLINED` or `NOT_SENT` | Nothing. It's fine. |

- A charge is about the amount of its payment. A refund is about the amount of the refund.
- `ledger_minor` is what our books have, so only a `SUCCEEDED` attempt has one. For a duplicate, `psp_minor` is the sum of
  its lines.
- Attempts at `psp-b` don't belong to this file.

The file is in a table named `settlement_line`. The check makes it and fills it. If you want to try your query by hand, run
`./practice.sh check 7` once, so that there are attempts to compare with. Then make the table in `./practice.sh psql`:

```sql
CREATE TEMP TABLE settlement_line
  (attempt_ref uuid, kind text, amount_minor bigint, currency text);
INSERT INTO settlement_line VALUES
  ('00000000-0000-7000-8000-000000000101', 'charge', 1000, 'USD'),  -- fine
  ('00000000-0000-7000-8000-000000000103', 'charge', 2999, 'USD'),  -- a cent is missing
  ('00000000-0000-7000-8000-000000000999', 'charge', 1500, 'USD');  -- never heard of it
```

<details>
<summary>Hint: where do I start?</summary>

Not with the join. Write two small queries first, and look at the result of each one:

1. **Their list:** one row for each attempt, with the number of lines, the amount and the currency.
2. **Our list:** the attempts that count, each with its amount and its currency.

Put them into a `WITH`. Then the join is short.

</details>

<details>
<summary>Hint: the amount of an attempt</summary>

A refund attempt has a `refund_id`, and a charge doesn't. What does a left join to `refund` give you for a charge? And
which function takes the first value that isn't NULL?

</details>

<details>
<summary>Hint: keep both sides, and name what you find</summary>

```sql
SELECT film,
  CASE WHEN t.film IS NULL THEN 'only on our list'
       WHEN o.film IS NULL THEN 'only on theirs'
       ELSE 'another number' END AS finding
FROM our_list o
FULL JOIN their_list t USING (film)
WHERE o.tickets IS DISTINCT FROM t.tickets;
```

`CASE` takes the first line that fits. So where in the list does a duplicate belong?

</details>

<details>
<summary>Hint: the amount is the same, but the currency isn't</summary>

You can compare two columns at once:

```sql
SELECT (100, 'USD') IS DISTINCT FROM (100, 'EUR');  -- true
```

</details>

## Check it

```bash
./practice.sh check 7
./practice.sh check all    # all seven lessons, one after the other
```

## The whole picture

This is what you have built. `PK` is the primary key, `FK` a foreign key, `UK` a unique one, and `?` means that the value
may be missing. The lines from `merchant` are left out again, except for the first two.

![The final ERD with all columns of the ten tables](diagrams/erd-final.svg)

## Optional · Two more questions

There is no check for these two. Write an `INSERT` or an `EXPLAIN` that proves your answer.

<details>
<summary>Which foreign keys should have an index?</summary>

Look for the queries that ask for the many side. `q4_balances.sql` looks for all slips of an account, and your trigger
looks for all slips of an envelope.

```sql
SET enable_seqscan = off;  -- only to see if there is another way at all
EXPLAIN (COSTS OFF) SELECT * FROM journal_entry WHERE account_id = 1;
```

PostgreSQL reads a small table from start to end, even if there is an index, because that is faster. That is why the first
line is needed here. Never use it in a real service.

</details>

<details>
<summary>Can a slip of merchant 42 use an account of merchant 43?</summary>

Try it. Both rows exist, so both foreign keys are happy, and still the row is nonsense. A foreign key can have two columns:

```sql
CREATE TABLE hall (
  cinema_id bigint NOT NULL,
  hall_id   bigint PRIMARY KEY,
  UNIQUE (cinema_id, hall_id)
);
CREATE TABLE screening (
  cinema_id bigint NOT NULL,
  hall_id   bigint NOT NULL,
  FOREIGN KEY (cinema_id, hall_id) REFERENCES hall (cinema_id, hall_id)
);
```

Now a screening can't use a hall of another cinema. Where in the ten tables would you want this? What does it cost?

</details>

## Some choices are yours

The project's documents say what the tables have to do, but they don't name every column. So this course had to choose. When
you build the real thing, choose again.

| Open question | This course | You could also |
|---|---|---|
| How do we find the key of a request that died? | `idempotency_key.attempt_ref` | Write the key into `payment_attempt` |
| Which type has the stored answer? | `text`, so that it stays the same | `bytea`. Not `jsonb`: it changes the text. |
| How does an account name its PSP? | A column `processor` that the other types leave empty | One account type for each PSP |
| How does an attempt name its refund? | `payment_attempt.refund_id` | |
| Where is the PSP's own number? | `payment_attempt.processor_ref` | |
| Where is the reason for a declined payment? | `payment.decline_reason`, as in `refund` | Read it from the last attempt |
| What are the other states called? | `PENDING` for an event, `OPEN` and `RESOLVED` for a break | |
| What is the amount of a duplicate? | The sum of its lines | One line's amount, and the number of lines |
| Which type has a state? | `text` with a `CHECK` | A PostgreSQL enum. You can add a value to it, but never remove one. |

A decision that changes the architecture needs an ADR: see [AGENTS.md](../../AGENTS.md#working-on-a-task).

## From here to issue #6

[Issue #6](https://github.com/nirmata78/payment-runtime-lab/issues/6) wants the same ten tables in the Java service. You
have almost everything:

| You have | The issue wants |
|---|---|
| Seven SQL files | Flyway migrations. By default, Flyway looks for them in `src/main/resources/db/migration`, with names such as `V001__payment.sql`. |
| Merchant 42 and its accounts | Seed data for merchants, accounts and fee rates |
| The checks of lessons 3 and 5 | Three Java tests: `S1-one-live-charge`, `S2-ledger-always-balances` and `S2-journal-append-only`. `make verify-java` runs them. |
| Ten tables | jOOQ reads them, and generates Java classes |

Three things are different there:

- **Nothing has run yet.** So you don't have to repeat your seven steps. You can write each table with all its columns from
  the start, in fewer files.
- **Two users.** Flyway connects as `ledger_java_owner`, and the service as `ledger_java_app`. So the rights are a part of
  the migrations.
- **Go gets the same schema.** The end-to-end suite will compare the tables, constraints, indexes and triggers of both
  databases. Names that you choose yourself are easier to keep equal than names that PostgreSQL makes up.

## In the project

- [Architecture §7](../../docs/architecture.md#7-refunds-webhooks-reconciliation) has the full rules. An attempt that is
  still `UNKNOWN` is settled first. And a charge that the file doesn't have is only called missing after 3 days, because the
  file may simply be late.
- [FR4](../../docs/prd.md#fr4--reconcile-our-books-against-the-psps) has the acceptance criteria.

Back to the [overview](README.md)
