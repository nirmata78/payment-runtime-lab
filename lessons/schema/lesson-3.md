# Lesson 3: What you asked for, and what you tried

Watch `videos/lesson-3.mp4` first, then do the three steps below.

We ask the PSP to charge the card, and the line goes dead. Was the card charged? "It failed" may charge the customer
twice. "It worked" may ship a lamp that nobody paid for. The only honest answer is "we don't know yet", and your tables
must be able to say it.

## In short

- A timeout is not a no.
- What the shop **wants** is one entity: a payment, or a refund. What we **tried** is another one: an attempt, one row for
  each call to a PSP.
- First write the attempt down and commit, then call. If the service dies during the call, the row is still there.
- "Unique, but only among the living" is a **partial unique index**.
- First read, then write: in between, the world can change. So ask and write in one statement. `UPDATE 0` is an answer,
  not an error.

## The drawings

The life of a payment. Look for the arrows that are not there, too:

![CREATED leads to CAPTURED, DECLINED or UNKNOWN. UNKNOWN leads to CAPTURED or DECLINED. CAPTURED leads to REFUNDED.](diagrams/state-payment.svg)

Two new tables, and three new columns in `payment`:

![payment gets decline_reason, refunded_minor and version. refund and payment_attempt are new, and a refund attempt points to its refund.](diagrams/erd-3.svg)

## Step 1 · On paper

| Day | What happens |
|---|---|
| Monday | The customer pays $100 for the lamp. The PSP says yes. |
| Tuesday | The customer sends the lampshade back. The shop returns $20. |
| Tuesday | For the refund, the PSP is silent. |

Write down every row of `payment`, `refund` and `payment_attempt`, with its state. How much of the payment is refunded?

<details>
<summary>Answer</summary>

Four rows.

| Table | Row |
|---|---|
| `payment` | `CAPTURED`, `amount_minor` 10000, `refunded_minor` **2000** |
| `refund` | `UNKNOWN`, `amount_minor` 2000 |
| `payment_attempt` | `CHARGE`, `SUCCEEDED` |
| `payment_attempt` | `REFUND`, `UNKNOWN`, with its refund, and with the time when we ask the PSP again |

Why 2000, if we don't know whether the refund worked? Because it may have. If we said 0, the shop could refund the full
$100 on top, and $120 would go back. So the amount is reserved before the call, and given back only if the refund is
declined or was never sent.

</details>

## Step 2 · Two tables and three columns: `sql/3_attempt_refund.sql`

It is the biggest file of the course, but you know almost every piece. Every key here is a UUID that the service makes.

**`payment`** gets three columns:

| Column | Rule |
|---|---|
| `decline_reason` | `PSP_DECLINED`, `NOT_SENT` or `NEVER_LANDED`. A `DECLINED` payment has a reason, and no other payment does. |
| `refunded_minor` | Starts at 0. Never below 0, and never above the amount of the payment. |
| `version` | Starts at 1. |

**`refund`** is what the shop wants to give back:

| Column | Rule |
|---|---|
| `payment_id` | One payment can have many refunds. |
| `amount_minor` | The same limits as in `payment` |
| `state` | `CREATED`, `UNKNOWN`, `SUCCEEDED` or `DECLINED`. Starts as `CREATED`. |
| `decline_reason` | The same rule as in `payment` |
| `created_at`, `updated_at` | As in `payment` |

**`payment_attempt`** is one call to a PSP:

| Column | Rule |
|---|---|
| `kind` | `CHARGE` or `REFUND` |
| `refund_id` | A `REFUND` names its refund, and a `CHARGE` has none. |
| `state` | `ATTEMPTING`, `UNKNOWN`, `SUCCEEDED`, `DECLINED` or `NOT_SENT`. Starts as `ATTEMPTING`. |
| `processor` | The PSP that we called |
| `processor_ref`, `next_inquire_at`, `resolved_at`, `settled_at` | We don't know them at first: the PSP's own number, when we ask again, when we knew the answer, and when it was in the PSP's file. |
| `created_at` | As always |

**One live charge.** This is the most important line of the project. A second charge for the same payment is refused while
the first one is running, unknown or done. Refunds don't count, and a charge that was declined or never sent doesn't
either.

<details>
<summary>Hint: refunds never go above the amount</summary>

This rule compares two columns of one row. Which guard sees a whole row? In a table that exists, you add it like this:

```sql
ALTER TABLE screening
  ADD CONSTRAINT not_oversold CHECK (seats_sold BETWEEN 0 AND seats_total);
```

</details>

<details>
<summary>Hint: a reason if it is declined, and only then</summary>

You wrote this kind of rule in lesson 2, for the PSP of a clearing account. What are the two questions this time?

</details>

<details>
<summary>Hint: one live charge</summary>

Which of the five states mean "this charge may have taken the money, or still can"? Only these rows go into the index, and
only if they are charges. This is how the cinema does it with its seats:

```sql
CREATE UNIQUE INDEX one_live_booking
ON booking (screening_id, seat_no)
WHERE state IN ('HELD', 'PAID');
```

What has to be unique among the living charges? It's one column.

</details>

<details>
<summary>Hint: relation "refund" does not exist</summary>

A table can only point to a table that is already there. Which of the two comes first?

</details>

## Step 3 · One statement: `sql/q3_capture.sql`

The PSP says that it charged the card. Move one payment to `CAPTURED`, raise its `version` by one, and set `updated_at` to
now.

It must survive two things. The same news arrives twice. And the payment was already declined when the news arrives. In
both cases nothing changes, and `UPDATE 0` is a good answer.

Write `:'payment_id'` where the ID belongs. That is a variable of psql, which puts the value in quotes before it sends the
statement. The check fills it in. In `./practice.sh psql`, you can do the same by hand:

```text
\set payment_id 00000000-0000-7000-8000-000000000001
SELECT * FROM payment WHERE payment_id = :'payment_id';
```

<details>
<summary>Hint: move only from the right place</summary>

Go back to the drawing. From which states does an arrow lead to `CAPTURED`? The statement has to ask that, in its
`WHERE`:

```sql
UPDATE booking SET state = 'PAID'
WHERE booking_id = 3 AND state = 'HELD';
```

</details>

## Check it

```bash
./practice.sh check 3
```

Look for the lines that start with `S1-one-live-charge`. That is an acceptance criterion of
[issue #6](https://github.com/nirmata78/payment-runtime-lab/issues/6), and you have just met it.

## In the project

- [Architecture §4](../../docs/architecture.md#4-outcomes-states-and-inquiry) says which answer of the PSP leads to which
  state, and when we ask again.
- Writing the attempt first is [hard rule 4](../../AGENTS.md#hard-rules). Never charging again after a silence is rule 5.
- [Architecture §7](../../docs/architecture.md#7-refunds-webhooks-reconciliation) shows how a refund reserves its amount:
  with a conditional `UPDATE`, like yours.

Next: [Lesson 4 · Where is the money?](lesson-4.md)
