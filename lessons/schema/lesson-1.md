# Lesson 1: One payment, one table

Watch `videos/lesson-1.mp4` first, then do the three steps below. How to start PostgreSQL is in the
[README](README.md#start).

A customer buys a lamp for $100 and pays by card. Tomorrow someone will ask: was it paid, how much was it, and when?
Today you build the table that knows the answers.

## In short

- An **entity** is a kind of thing that you keep cards about. It becomes a table, and what you know about it becomes the
  columns.
- A column answers a question. No question, no column.
- Money is a whole number of the smallest unit, and it always has a currency. $100.00 is `10000` and `USD`.
- `CHECK` only refuses a clear no. NULL means "we don't know", so it passes. That is why `CHECK` almost always travels
  with `NOT NULL`.

## The drawing

![The table payment: payment_id uuid as primary key, amount_minor bigint, currency text, state text, created_at and updated_at timestamptz](diagrams/erd-1.svg)

Name on the left, type on the right. `PK` marks the primary key. `timestamptz` is short for `timestamp with time zone`.

## Step 1 · On paper

A colleague sends you this table, and PostgreSQL accepts it. Find at least six problems before you open the answer.

```sql
CREATE TABLE payment (
  id          integer,
  amount      float,
  card_number text,
  status      text,
  date        timestamp
);
```

<details>
<summary>Answer</summary>

| Problem | Why it hurts |
|---|---|
| There is no primary key. | Two rows can have the same `id`, or none at all. Then "payment 5" means nothing. |
| `amount` is a `float`. | It can't hold a tenth exactly. |
| There is no currency. | 100 what? |
| `card_number` | The project never stores one. It's [hard rule 14](../../AGENTS.md#hard-rules). |
| `status` takes any text. | `paid`, `PAID` and `banana` are all fine. |
| `date` is a `timestamp` without a time zone. | "10:00" is another moment in another place. And which date is it: created, paid, changed? |
| Nothing is `NOT NULL`. | `INSERT INTO payment DEFAULT VALUES` works, and the row says nothing. |
| Nothing limits the amount. | −5 is accepted. |
| Nothing says when the row last changed. | "Unknown" since a minute ago, or since last week? |
| `integer` as the key | A program can't make the next number by itself. Our service needs the ID before it writes anything. |

</details>

## Step 2 · The table: `sql/1_payment.sql`

The names and the types are in the drawing. These are the rules:

| Column | Rule |
|---|---|
| `payment_id` | The key. The service makes it, a UUID version 7, and always sends it along. |
| `amount_minor` | From 1 to 999,999,999,999 |
| `currency` | Exactly three capital letters, for example `USD` |
| `state` | `CREATED`, `UNKNOWN`, `CAPTURED`, `DECLINED` or `REFUNDED`. If nobody says anything, it's `CREATED`. |
| `created_at`, `updated_at` | If nobody says anything, it's the time of the insert |

Nothing may be missing.

<details>
<summary>Hint: exactly three capital letters</summary>

`~` compares a text with a pattern. Here is a door code of exactly four digits:

```sql
CREATE TABLE door (
  code text NOT NULL CHECK (code ~ '^[0-9]{4}$')
);
```

`^` is the start of the text, and `$` is its end. What would happen without them? Try `'x1234y'`.

</details>

<details>
<summary>Hint: from one number to another, and a value that fills itself in</summary>

```sql
CREATE TABLE ticket (
  seat    integer     NOT NULL CHECK (seat BETWEEN 1 AND 120),
  sold_at timestamptz NOT NULL DEFAULT now()
);
INSERT INTO ticket (seat) VALUES (12);
```

`BETWEEN` includes both ends.

</details>

<details>
<summary>Hint: the check says "the drawing says bigint, yours is bigint?"</summary>

The `?` means that your column accepts NULL. But it has a `CHECK`, so how does a NULL get in? What does your `CHECK` answer
when the amount is NULL: yes, no, or "I don't know"? And which of these answers does it refuse?

</details>

## Step 3 · The query: `sql/q1_unfinished.sql`

All payments that don't have a final answer yet, the oldest first. Columns: `payment_id`, `state`.

The question behind it is "was the card charged?". Which of the five states don't answer it? A captured payment may still
be refunded one day, but that question is answered.

<details>
<summary>Hint: one of several words, and an order</summary>

```sql
SELECT title, rating FROM film
WHERE rating IN ('ALL', '12')
ORDER BY created_at;
```

</details>

## Check it

```bash
./practice.sh check 1
```

Then try to break your table yourself. `./practice.sh psql` opens it, and `\d payment` shows all its rules. PostgreSQL
built their names from the table and the column. With `CONSTRAINT` you choose a name yourself, and that is what you will
read in the log one day:

```sql
CREATE TABLE hall (
  seats integer NOT NULL CONSTRAINT seats_above_zero CHECK (seats > 0)
);
```

## In the project

- The states and the limit of the amount come from the contract, [`api/v1/openapi.yaml`](../../api/v1/openapi.yaml).
- Whole cents are [hard rule 1](../../AGENTS.md#hard-rules). No card numbers is hard rule 14.

Next: [Lesson 2 · Who gets the money](lesson-2.md)
