# ADR-0003: Poll the outbox in v1; add Debezium, Kafka and a balance projector only on measured triggers

**Status:** Accepted 2026-12-28 · **Date:** 2026-12-25, amended 2026-12-28

## Context

Every payment change must reach the merchant at least once (`[S3-no-lost-event]`), and checkout must not wait for it.
Finance needs our books compared with the PSP's. Auditors need balances.

SD-44's main design solves these with Debezium and Kafka, an asynchronous balance projector, and Spark. It is sized for
10,000 payments per second. Its own chapter 5 says that below about 1,000 per second, one primary and a polled outbox
are the better choice.

The lab's design rate is 250 payments per second. That is a little over 250 events and about 500 checkout commits per
second.

## Decision

**v1 uses PostgreSQL and nothing else.**

- **Events.** The `outbox_event` row is written in the same commit as the state change. A poller claims due rows with
  `FOR UPDATE SKIP LOCKED`, commits, then sends the webhooks. It polls every 100 ms when idle, and again at once after
  a full batch.
- **Balances.** Summed from `journal_entry` on each read. There is no balance table.
- **Reconciliation.** A command run by hand. It loads the PSP's file into a temporary table and joins on `attempt_ref`.

**v2 is started by a measurement, not by a feeling.** Each step has its own trigger, and they are independent:

| v2 step | Start when | Where we see it | What it costs |
|---|---|---|---|
| Debezium to Kafka or Redpanda | More than 1,000 events/s, sustained for an hour | Rate of new `outbox_event` rows | Two more systems to run. If the connector stalls, PostgreSQL keeps its log and can fill the disk, so `max_slot_wal_keep_size` must be set from the first day. v1's poller stays as the fallback, as in SD-44. |
| `account_balance` projector | One merchant's reads and writes slow each other down: entry reads above 200 ms p99, or checkout overhead up 10 % while they run | k6 hot-merchant profile, `payment_internal_overhead_seconds` | Balances lag slightly and must say so |
| Shards keyed by `merchant_id` | More than 1,200 commits/s, sustained for an hour | `pg_stat_database.xact_commit` | The shard key is very hard to change later |
| Separate webhook limit per endpoint | One failing endpoint pushes other merchants' delivery above 5 s p99 | `outbox_oldest_age_seconds`, per merchant | More queues and settings |
| Scheduled reconciliation service | It has to run daily without anyone starting it | Missed runs | A scheduler, alerts and an on-call owner |

1,000 events/s is SD-44's figure, and illustrative. 1,200 commits/s comes from this project's brief; SD-44 plans 2,000
for one primary, half of what it expects one to reach. M3 replaces both with values measured on a named host. The other
limits are our proposals.

A v2 step is built in both services or in neither.

**Two traps to remember**

- **IDs are not in commit order.** PostgreSQL hands out `entry_id` before the commit. A reader that asks for "everything
  above the last ID I saw" can skip a row whose transaction commits late, and never see it. That is why the v1 poller
  selects by status, and why the v2 projector must follow the write-ahead log's order, not `entry_id`.
- **Never send a webhook inside the claiming transaction.** One slow merchant would hold locks and a connection for as
  long as it takes to answer.

## Options considered

| Option | Why not in v1 |
|---|---|
| Debezium and Kafka from the start | Two more systems, for a quarter of the load that justifies them. They would also dominate a comparison of two runtimes. |
| Send the event right after the commit | A crash between the two loses the event for good |
| `LISTEN`/`NOTIFY` | Notifications sent while the listener is disconnected are lost. It could speed up the poller later, but can't replace it. |
| Poll by "ID above the last one seen" | Skips rows that commit late, as described above |
| Update a balance row in the checkout transaction | Every payment for a busy merchant would queue for one row lock. SD-44 estimates a limit near 670 per second. |

## Consequences

- **Good:** one database holds everything, so state, entries and event commit together, and a laptop can run it.
- **Good:** the poller is part of what we compare, because each service implements its own.
- **Cost:** webhooks are delayed by polling. SD-44 estimates 100–500 ms, and M3 measures it.
- **Cost:** outbox rows are updated several times and leave dead rows behind. Delivered rows are deleted after 7 days.
- **Cost:** reading the balance of a very busy account gets slower as entries grow. That is the projector's trigger.

**Look again when** any trigger in the table is met.

## Amendment, 2026-12-28

Milestone M5 builds the first v2 step, Debezium to Kafka or Redpanda, **to learn how it works, not because a trigger was
met.** It starts only after the M3 report, so it can't affect the comparison. The poller stays the default and the
fallback, the step is built in both services, and the results are reported separately. The other v2 steps still wait for
their triggers.

## Sources

Read on 2026-12-25.

- [SD-44 reference design](https://github.com/nirmata78/design-room/tree/main/solutions/SD-44-payments-ledger), as of 2026-12-25: V1 for the outbox and the balance row, challenge 3 for reconciliation, chapter 5 for the crossover
- PostgreSQL 18: [`SELECT … SKIP LOCKED`](https://www.postgresql.org/docs/18/sql-select.html) · [constraint triggers](https://www.postgresql.org/docs/18/sql-createtrigger.html)
