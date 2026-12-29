# Lesson 6: Asked twice, charged once

Watch `videos/lesson-6.mp4` first, then do the three steps below.

This time our own answer gets lost. The shop asked for $100, the card was charged, and the shop never heard about it. So
it asks again, which is the right thing to do. How do you know that it isn't a second lamp?

And the other direction: how do you tell the shop what happened, and make sure that the message is never lost?

## In short

- Only the one who asks can know if it's the same wish. So the shop makes a **key** and sends the same key when it asks
  again.
- Insert first, never look first. `ON CONFLICT DO NOTHING` says who won: one row is "mine", zero rows is "somebody was
  faster".
- Don't send a message in the middle of a payment. Write down **in the same commit** that it has to be sent. That is an
  outbox.
- `FOR UPDATE SKIP LOCKED`: many workers, one list, and nobody waits.
- A worker moves its jobs a little ahead before it starts. If it dies, they come due again by themselves. So an event can
  arrive twice, and that is why it has an ID.
- Don't look for "numbers above the last one". Numbers are handed out in order, but commits are not.

## The drawing

![idempotency_key has the merchant and the key as its primary key, a hash, a state, an optional attempt, the optional answer and an expiry time. outbox_event has its merchant, payment, type, payload, status, attempts and next attempt time.](diagrams/erd-6.svg)

`idempotency_key` has two columns marked `PK`. Together, they are its primary key.

## Step 1 · On paper

The shop sends five requests, one after the other. What do you answer? And how often is the card charged?

| | The shop sends |
|---|---|
| 1 | Key **K-9**, a lamp for $100 |
| 2 | K-9 again, while the first one is still running |
| 3 | K-9 again, after it was finished |
| 4 | K-9, a lamp for **$200** |
| 5 | **K-10**, a lamp for $100 |

<details>
<summary>Answer</summary>

| | We answer | The card |
|---|---|---|
| 1 | `201`, once the PSP says yes | Charged |
| 2 | `409` with `Retry-After: 1`: ask again in a second | Not touched |
| 3 | The stored answer, word for word, with the header `Idempotency-Replayed: true` | Not touched |
| 4 | `422`: this key belongs to another request | Not touched |
| 5 | `201`. A new key is a new wish. | Charged |

Two charges, for two wishes.

</details>

## Step 2 · Two tables, their rights and an index: `sql/6_keys_events.sql`

**`idempotency_key`** remembers what a shop asked for, and what we said:

| Column | Rule |
|---|---|
| `merchant_id`, `idem_key` | Two shops may choose the same word. |
| `request_hash` | A SHA-256 of the request, so exactly 32 bytes. |
| `state` | `IN_PROGRESS` or `COMPLETED` |
| `attempt_ref` | The attempt that this request started, as soon as there is one. An attempt belongs to one key only. |
| `response_status`, `response_body` | If the request is completed, both are there. If it's in progress, neither is. |
| `created_at`, `expires_at` | If nobody says anything, the key is made now and expires 7 days later. |

**`outbox_event`** is a message that has to go out:

| Column | Rule |
|---|---|
| `event_id` | A UUID that the service makes |
| `event_type`, `payload` | What happened, for example `payment.captured`, and the details |
| `status` | `PENDING`, `DELIVERED` or `PARKED`. Starts as `PENDING`. |
| `attempts` | How often we tried. Starts at 0, and never goes below. |
| `next_attempt_at` | A new event is due at once. |
| `created_at` | As always |

Both belong to a merchant, and an event belongs to a payment.

**The rights of `ledger_java_app`:** it reads, inserts, updates and deletes keys. If we're sure that the PSP never got
anything, we give the key back, and that deletes the row. Events are read, inserted and updated, but never deleted.

**An index** for the question "what's next?". It holds only the events that still have to go out.

<details>
<summary>Hint: exactly 32 bytes</summary>

`octet_length` counts bytes:

```sql
CREATE TABLE stamp (
  picture bytea NOT NULL CHECK (octet_length(picture) <= 4096)
);
```

</details>

<details>
<summary>Hint: seven days later</summary>

A default can't look at another column. But inside one transaction, `now()` is always the same moment:

```sql
CREATE TABLE voucher (
  bought_at   timestamptz NOT NULL DEFAULT now(),
  valid_until timestamptz NOT NULL DEFAULT now() + interval '1 year'
);
```

</details>

<details>
<summary>Hint: completed with an answer, in progress without one</summary>

It's the pattern from lesson 2 again, but there are two columns that may be empty. One rule for each of them is easier to
read than one rule for both. And an error tells you which half is missing.

</details>

<details>
<summary>Hint: why is the stored answer a text, if it is JSON?</summary>

Because we promise to repeat it word for word, and `jsonb` tidies up:

```sql
SELECT '{"b": 1,   "a": 2}'::jsonb;  -- {"a": 2, "b": 1}
```

</details>

## Step 3 · One statement: `sql/q6_claim.sql`

Claim the next events for one poller: up to **50** that are due, the longest waiting first. Move them **30 seconds** ahead,
and return their `event_id`.

Two pollers may run it in the same moment. Neither waits for the other, and no event goes to both. The check starts two of
them at once.

<details>
<summary>Hint: which events are due?</summary>

Two conditions: the event still has to go out, and its time has come. Your index should help with both.

</details>

<details>
<summary>Hint: choose and move in one statement</summary>

```sql
WITH due AS (
  SELECT job_id FROM print_job
  WHERE status = 'PENDING' AND next_try_at <= now()
  ORDER BY next_try_at LIMIT 2
  FOR UPDATE SKIP LOCKED
)
UPDATE print_job j
SET next_try_at = now() + interval '30 seconds'
FROM due WHERE j.job_id = due.job_id
RETURNING j.job_id;
```

Why isn't `FOR UPDATE SKIP LOCKED` enough? A lock ends at the commit, and we want to commit before we send anything.

</details>

<details>
<summary>Hint: "canceling statement due to lock timeout"</summary>

The second poller had to wait for the first one. Which two words tell it not to?

</details>

## Check it

```bash
./practice.sh check 6
```

Then see it with your own eyes. Open `./practice.sh psql` in two terminals. In the first one, type `BEGIN;` and run your
claim. Now run it in the second one. What do you get there? End the first one with `ROLLBACK;`.

## In the project

- [Architecture §5](../../docs/architecture.md#5-idempotency) has the whole life of a key, and the first statement of every
  request. Insert first is [hard rule 3](../../AGENTS.md#hard-rules).
- [Architecture §7](../../docs/architecture.md#7-refunds-webhooks-reconciliation) says how events are sent, and when we give
  up.
- [ADR-0003](../../docs/adrs/ADR-0003-skip-locked-outbox-and-v2-cdc-trigger.md) explains why v1 asks the table again and
  again, and doesn't use Kafka.
- One commit holds the new state, the envelope, the stored answer and the event. That is hard rule 6, and now you have a
  table for each of them.

Next: [Lesson 7 · The other side's books](lesson-7.md)
