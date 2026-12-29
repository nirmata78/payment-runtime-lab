# Lesson 4: Where is the money?

Watch `videos/lesson-4.mp4` first, then do the three steps below.

The shop calls and asks two questions. How much do you owe me? And why? A number in a column can answer the first one.
Only a list of everything that moved can answer both. That list is the ledger.

## In short

- Store the movements. The balance is their sum. A stored balance forgets how it got there, and every payment would have
  to queue for the same row.
- Every movement is written down twice, and the two sides add up to zero.
- **Plus says where the money is. Minus says whose money it is.** The PSP has $100 for us: +10000. It belongs to the shop
  and to us: −9700 and −300.
- An envelope (`journal_txn`) says what happened. The slips in it (`journal_entry`) say which account and how much.
- Every attempt has one envelope at most. Then the same news can arrive three times, and the money is still in the books
  once.
- Nobody uses an eraser. A mistake is put right with a new envelope.

## The drawings

The lamp for $100, and $20 back for the lampshade. Every row adds up to zero, and the columns add up to the balances:

![Capture: +10000 PSP clearing, −9700 merchant payable, −300 fee revenue. Refund: −2000 and +2000. Balances: 8000, −7700, −300.](diagrams/postings.svg)

The envelope and the slips as tables:

![journal_txn points to one payment_attempt. journal_entry points to its journal_txn and to an account, and has signed_minor.](diagrams/erd-4.svg)

`0..1` means that an attempt has no envelope yet, or has one.

## Step 1 · On paper

Write the slips of these three envelopes: the account, and the amount in cents with its sign. The fee is 3 %.

1. A payment of $50.00
2. A refund of $20.00 from it
3. A payment of $0.33

Then add up every envelope.

<details>
<summary>Answer</summary>

| Envelope | `PSP_CLEARING` | `MERCHANT_PAYABLE` | `FEE_REVENUE` | Sum |
|---|---|---|---|---|
| Payment of $50.00 | +5000 | −4850 | −150 | 0 |
| Refund of $20.00 | −2000 | +2000 | | 0 |
| Payment of $0.33 | +33 | −33 | | 0 |

- We keep our fee when money goes back. That is assumption A5 in the [PRD](../../docs/prd.md#6-assumptions).
- 3 % of 33 cents is 0.99 cents. The fee is rounded down, so it's 0, and a slip of 0 is not written at all.

</details>

## Step 2 · The journal: `sql/4_ledger.sql`

| Table | Rules |
|---|---|
| `journal_txn` | `kind` is `CAPTURE` or `REFUND`. |
| | Every envelope belongs to an attempt, and an attempt has one envelope at most. |
| `journal_entry` | Every slip belongs to an envelope and to an account. |
| | `signed_minor` is never 0. |

PostgreSQL gives out both numbers, `txn_id` and `entry_id`. There are no new tools here: you know them all from lessons 1
to 3.

That every envelope adds up to zero is not part of this file. It's the subject of lesson 5.

## Step 3 · The shop's answer: `sql/q4_balances.sql`

The balance of every account of one merchant. An account without slips is on the list too, with 0. Columns: `type`,
`processor`, `currency`, `balance_minor`. The balance is in whole cents, a `bigint`. Write `:'merchant_id'` where the ID
belongs.

<details>
<summary>Hint: an account without slips</summary>

Two things can go wrong. The account isn't there at all: which join keeps it? Or its balance is empty: what is the sum of
nothing?

```sql
SELECT coalesce(sum(boxes), 0) FROM stock_leg WHERE shelf = 'lobby';
```

`coalesce` takes the first value that isn't NULL.

</details>

<details>
<summary>Hint: "numeric" instead of "bigint"</summary>

The sum of many `bigint` could be too big for a `bigint`, so PostgreSQL returns a `numeric`. `::bigint` turns it back.
Where does it go: around the sum, or around the whole expression?

</details>

<details>
<summary>Hint: two accounts have the same type</summary>

There are two `PSP_CLEARING` accounts, one for each PSP. If you make a pile for each **type**, they end up on the same one.
What identifies an account?

</details>

## Optional · Post a capture: `sql/q4_post_capture.sql`

One statement that takes an attempt and writes the whole envelope of its capture, with two or three slips. Write
`:'attempt_ref'` where the reference belongs. It is the hardest query of the course.

What it has to get right:

- The fee is rounded down, and the shop gets the rest. $9.99 has a fee of 29 cents, and the shop gets 970.
- The money goes to the clearing account of the PSP that took the charge.
- If the fee is 0, there is no slip for it.

<details>
<summary>Hint: what do you have to know?</summary>

Start with a `SELECT` that finds everything about one attempt: the merchant, the currency, the amount, the fee and the
PSP. Which tables does it need? Get this one right before you insert anything.

</details>

<details>
<summary>Hint: an envelope and its slips in one statement</summary>

```sql
WITH m AS (
  INSERT INTO stock_move (reason) VALUES ('friday')
  RETURNING move_id
)
INSERT INTO stock_leg (move_id, shelf, boxes)
SELECT m.move_id, l.shelf, l.boxes
FROM m, (VALUES ('cellar', -3), ('counter', 3), ('kiosk', 0)) AS l (shelf, boxes)
WHERE l.boxes <> 0;
```

`WITH` can have more than one part. A first one could find the facts, a second one could write the envelope.

</details>

<details>
<summary>Hint: from an account type to an account</summary>

Your slips know a type, and the clearing slip knows a PSP. The table `account` knows the ID. When you join them, compare
the PSPs with `IS NOT DISTINCT FROM`. Why doesn't `=` work for the fee account?

</details>

## Check it

```bash
./practice.sh check 4
```

## In the project

- [Architecture §6](../../docs/architecture.md#6-data-model) has the same example with $100 and $20.
- The balance is always read from the entries and never stored. That is
  [FR5](../../docs/prd.md#fr5--explain-get-v1paymentsid-and-get-v1accountsidentries) in the PRD.
- Accountants say debit for plus and credit for minus, and so does the project's contract.

Next: [Lesson 5 · Rules that hold at the commit](lesson-5.md)
