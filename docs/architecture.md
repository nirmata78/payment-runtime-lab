---
title: payment-runtime-lab architecture
active_implementation_stage: v1
documented_stages: [v1, v2]
updated: 2026-12-28
---

# payment-runtime-lab · Architecture

How the system in [`prd.md`](prd.md) is built. Every limit, state and table here applies to **both** services unless
it says otherwise. Reasons and rejected options are in [`adrs/`](adrs/index.md).

**Contents:** [1 Shape and stage](#1-shape-and-stage) · [2 Repository layout](#2-repository-layout) ·
[3 Checkout path](#3-checkout-path) · [4 Outcomes, states and inquiry](#4-outcomes-states-and-inquiry) ·
[5 Idempotency](#5-idempotency) · [6 Data model](#6-data-model) ·
[7 Refunds, webhooks, reconciliation](#7-refunds-webhooks-reconciliation) ·
[8 Resilience and runtime controls](#8-resilience-and-runtime-controls) · [9 PSP stub](#9-psp-stub) ·
[10 Tests, metrics, benchmarks](#10-tests-metrics-benchmarks) · [11 Evolution](#11-evolution-v1-to-v2) ·
[12 Connection to SD-44](#12-connection-to-sd-44)

## 1. Shape and stage

**Active stage: `v1`.** Build only what is marked v1. `v2` is a documented path. Nothing in it starts until a trigger
in [§11](#11-evolution-v1-to-v2) is met, except M5's Kafka learning step.

> **Two different "v1"s.** Lab stages `v1` and `v2` are not SD-44's design versions V1–V3. Lab v1 is the small-scale
> path from SD-44's chapter 5 (one PostgreSQL primary, polled outbox), plus what its challenges 1 to 3 add: attempts and
> inquiry, limits per PSP, and reconciliation.

There are two payment services, `payment-go` and `payment-java`. Each is **one process** with its own database, doing
four jobs:

1. the HTTP API;
2. an inquiry worker that resolves `UNKNOWN` outcomes;
3. an outbox poller that sends webhooks;
4. a `reconcile` command, run by hand.

Both call the same fault-injecting PSP stub, which runs twice, as `psp-a` and `psp-b`. The container diagram is in
the [README](https://github.com/nirmata78/payment-runtime-lab#architecture).

## 2. Repository layout

| Path | What it holds | From |
|---|---|---|
| `api/v1/openapi.yaml` | The one API contract, OpenAPI 3.1. Changed first, before either service. | M1 |
| `services/payment-go/` | Go: `net/http`, `pgx/v5`, `sqlc`, `goose`, `context.WithTimeout`, hand-written wiring, Prometheus client | M2 |
| `services/payment-java/` | Java 25: Javalin 7 on Jetty 12 with virtual threads, jOOQ, HikariCP, Flyway, Jackson, hand-written constructor wiring, generational ZGC, Micrometer | M1 |
| `stubs/psp-stub/` | The fault-injecting PSP, in Go | M1 |
| `tests/e2e/` | One black-box suite, run unchanged against either service | M1, complete in M3 |
| `benchmarks/k6/` | One set of load profiles, run unchanged against either service | M3 |
| `deploy/` | Docker Compose file, container limits, database set-up; Terraform for GCP | M1, Terraform in M4 |

The services share the contract, the database rules, the limits and the metric names. They share **no code**, and each
owns its migrations.

**What must match, and what may differ.** Behaviour, schema, limits, poll intervals and log level must match. So must
the way a service is run and watched: `GET /healthz` answers `200` once it is up, `GET /metrics` serves text for
Prometheus, `HTTP_HOST` and `HTTP_PORT` set the address, and after `SIGTERM` running requests get 5 s to finish. Both
services also use SD-44's three layers: domain (rules, no libraries), application (use cases and ports) and adapters
(HTTP, SQL, PSP client), with dependencies pointing inwards. Inside that frame, don't copy code from one language to
the other. Each service should look normal to an experienced engineer in its language.

**Parity traps.** "Same contract" does not mean "same defaults". Each of these is covered by a test:

- **Hidden retries.** Go's HTTP client re-sends a request by itself after some connection failures if it carries an
  `Idempotency-Key` header. Our `attempt_ref` therefore travels in the body, never in that header.
- **Timeouts that stop early.** On Java 25, `HttpRequest.timeout` ends when the response headers arrive. A 500 ms
  timeout let a 3 s body run to its end (checked on 25.0.3). Wait for the complete response instead, for the time that
  is left. Go's context already covers the body.
- **Loose JSON.** Jackson's defaults read `50.75` as `50`, `"5000"` as `5000` and a missing amount as `0`, without an
  error (checked with 2.23.1). Go reads a missing amount as `0` too, even with the stricter `encoding/json/v2` (checked
  on 1.27.5). Don't rely on the defaults. Both services accept only a plain integer, and answer `400` to unknown,
  missing and repeated fields.
- **Client disconnects.** Go cancels the request's context when the client hangs up. Java doesn't. See §3.
- **Timestamps.** Both languages print a varying number of decimals. The contract fixes RFC 3339, UTC, exactly six.

**PCI DSS boundary and token handling.** Under PCI DSS v4.0.1, any service that receives, processes, stores or logs
Cardholder Data (**CHD**: Primary Account Number / PAN, cardholder name, expiry date) or Sensitive Authentication Data
(**SAD**: CVV/CVC, PIN, full track or 3DS secrets — which may never be stored post-authorisation even inside a certified
vault) enters **Cardholder Data Environment (CDE / SAQ D)** scope. Both `payment-java` and `payment-go` stay completely
outside CDE scope:

- **Upstream tokenization.** In production, raw card details go straight from the buyer's browser or app to a PSP client
  SDK (*Stripe Elements / PaymentMethods*, *Adyen Web Drop-in / Components*) or to an isolated PCI token vault and
  egress proxy (*Basis Theory, VGS, Skyflow*, or an in-house CDE vault). Our API receives only an opaque surrogate
  `payment_token`.
- **Reject PAN leaks at the door.** Validation rejects any `payment_token` or `Idempotency-Key` containing 13–19
  consecutive digits (ignoring spaces and hyphens) with `400` and code `PAN_NOT_ALLOWED` before hashing, logging or
  touching PostgreSQL, so a misconfigured merchant client cannot contaminate our logs or database with CHD. A value in
  canonical UUID form (8-4-4-4-12) is exempt, because about 2 % of random UUIDs would match by chance. This check
  catches accidental leaks, and a leaked card number doesn't arrive in UUID form. It doesn't stop a caller who packs one
  inside a UUID on purpose, for example `41111111-1111-1111-8abc-def012345678`. We accept that risk.
- **Zero persistence and zero logging of `payment_token`.** `idempotency_key` stores only `request_hash` and the
  *response* body; `payment`, `payment_attempt` and `outbox_event` store only `attempt_ref` and processor references.
  `payment_token` lives in memory for the single outbound `charge` call (`inquire`, `refund` and `reconcile` never use
  it) and is redacted from structured logs, error details and metrics.
- **Multi-PSP failover caveat.** A token issued by Stripe's client SDK works only on Stripe, and an Adyen encrypted blob
  works only on Adyen. Failing over a real card charge from `psp-a` to `psp-b` therefore requires a PSP-agnostic token
  vault with a detokenizing egress proxy; optional milestone M7 models that isolated CDE boundary.

## 3. Checkout path

Two short database transactions surround one PSP call. This is the hard case, where the PSP charges the card and never
answers:

```mermaid
sequenceDiagram
    autonumber
    participant M as Merchant
    participant S as Payment service
    participant D as PostgreSQL
    participant P as PSP
    participant I as Inquiry worker
    M->>S: POST /v1/payments (key K-9, 5000 USD)
    S->>D: TX1: key IN_PROGRESS, payment CREATED, attempt A-101 ATTEMPTING
    S->>P: charge 5000 USD, attempt_ref A-101
    Note over P: charges the card,<br/>never answers
    Note over S: 1,500 ms cap reached,<br/>outcome ambiguous
    S->>D: TX2: attempt and payment UNKNOWN, answer stored, outbox row
    S-->>M: 202 UNKNOWN, within 2,000 ms
    I->>D: claim attempt A-101 when due
    I->>P: what happened to A-101?
    P-->>I: captured, reference PR-771
    I->>D: TX3: CAPTURED, balanced entries, outbox row
```

| Step | What happens | Our time (target) | Hard cap |
|---|---|---|---|
| Validate | Start the 2,000 ms deadline, parse, check the amount and currency | 10 ms | none |
| TX1 | Insert the key. If it exists, answer `409`, `422` or a replay and stop. Otherwise take a permit from the first PSP that is available (§8), insert `payment` and `payment_attempt`, commit. | 15 ms | 200 ms |
| PSP call | Send the charge with our own `attempt_ref` | none, this is the PSP's time | `min(1,500 ms, time left − 200 ms)` |
| TX2 | Record the outcome: states, journal entries, outbox row, stored answer. One commit. | 15 ms | 200 ms |

Our own steps add up to 40 ms. The PRD allows 90 ms because SD-44's budget includes 50 ms for the hop to a separate
adapter service, which this lab doesn't have. With every step at its cap, the total is 1,900 ms.

**Rules**

- **The attempt is committed before the call.** If the process dies mid-call, the `ATTEMPTING` row proves that a charge
  may exist.
- **No database connection is held during the PSP call.** §8 shows what that would cost.
- **One PSP call per request.** No retry and no failover once the attempt is written.
- **200 ms stays reserved for TX2.** A plain `min(cap, time left)` could spend the whole deadline on the PSP and leave
  no time to record `UNKNOWN`. If less than 300 ms is left for the PSP, we don't send.
- **After TX1, a client disconnect changes nothing.** A merchant hanging up must not cut a charge short or stop us
  recording it. In Go this means detaching the PSP call and TX2 from the request's context, and keeping the deadline.
- **If TX1 fails, the answer is `503`** with code `SERVICE_UNAVAILABLE`. Nothing was sent. The API never answers `500` on
  purpose.
- **If TX2 fails, the answer is `202 UNKNOWN`,** whatever the PSP said. Nothing is recorded yet, so the inquiry worker
  finishes the job.
- **The key comes before the permit.** A replay must work even when every permit is taken. If no PSP is available, TX1
  rolls back, the answer is `503`, and the key was never stored.

## 4. Outcomes, states and inquiry

`ProcessorPort` has four operations: `charge`, `refund`, `inquire` and `fetch_settlement`. Every call ends as a success
or in one of three error classes:

| Class | What we saw | Answer | Payment |
|---|---|---|---|
| `DECLINED` | An explicit decline code | `402` | `DECLINED` |
| `NOT_SENT` | Connection refused, connect timeout, too little time left to send, or a PSP `503` that its contract defines as "rejected before processing" | `503`, key released | `DECLINED`, reason `NOT_SENT` |
| `AMBIGUOUS` | Read timeout, connection lost after sending, `500`/`502`/`504`, an unreadable body, **any code we don't know** | `202` | `UNKNOWN` |

A payment that was recorded but never sent stays on record. Its `503` includes the `payment_id`, so the merchant can
match the `payment.declined` event that follows.

Unknown codes fall into `AMBIGUOUS` because that is the safe mistake. They also raise `psp_unmapped_code_total`.
Otherwise a new PSP code would quietly fill the queue while every other graph looks healthy.

```mermaid
stateDiagram-v2
    [*] --> CREATED: TX1 commits
    CREATED --> CAPTURED: PSP confirms
    CREATED --> DECLINED: PSP declines, or nothing was sent
    CREATED --> UNKNOWN: ambiguous, or the process died
    UNKNOWN --> CAPTURED: inquiry or settlement file
    UNKNOWN --> DECLINED: declined, or never landed
    CAPTURED --> REFUNDED: refunds reach the full amount
    DECLINED --> [*]
    REFUNDED --> [*]
```

Every transition is a conditional update that names the expected current state and raises `payment.version`. If it
changes no row, someone else already resolved the payment: read the result and post nothing.

**Inquiry worker**

- Picks up `UNKNOWN` attempts that are due, and `ATTEMPTING` attempts older than 10 s, whose request must have died.
- Claims rows with `FOR UPDATE SKIP LOCKED` and moves `next_inquire_at` 30 s ahead. The due time doubles as a lease, so
  rows claimed by a crashed worker come due again.
- Asks **only the PSP that got the attempt**, by `attempt_ref`. It never sends the charge again.
- Asks 15 s, 1 min, 5 min and 1 h after the call, then hourly up to 24 h. After that, only the settlement file can
  resolve it. Tests shorten this schedule, the 30 s below and the stub's delays together, from configuration.
- **"Not found" is final only 30 s after sending.** Before that, the charge may still be on its way. If one lands later
  anyway, reconciliation reports it as `MISSING_IN_LEDGER`.

## 5. Idempotency

The primary key `(merchant_id, idem_key)` decides which request wins. The first statement is always:

```sql
INSERT INTO idempotency_key (merchant_id, idem_key, request_hash, state)
VALUES ($1, $2, $3, 'IN_PROGRESS')
ON CONFLICT DO NOTHING;
```

One row inserted: this request owns the key. No row: read the existing one and answer.

| Existing row | Answer |
|---|---|
| Different `request_hash` | `422` |
| Same hash, `IN_PROGRESS` | `409`, `Retry-After: 1` |
| Same hash, `COMPLETED` | Stored status and body, with `Idempotency-Replayed: true` |
| Gone, because its owner just released it | `409`; the client's next try starts clean |

A duplicate that arrives during TX1 waits for that commit, at most 200 ms. This relies on `READ COMMITTED` isolation.

**Fingerprint.** SHA-256 over these fields, in this order, UTF-8, each followed by a newline: the literal `v1`, the
method, the path, then the validated body fields in contract order. It is built from parsed values, not raw bytes, so
formatting doesn't matter. The path is included, so reusing a key on another endpoint gives `422`. For a refund, the
merchant in the primary key comes from the payment.

**Lifecycle**

- A key keeps its answer only if the PSP may have received something. Every other refusal releases it.
- `NOT_SENT` deletes the key in the same transaction that closes the payment.
- If the process died, the inquiry worker marks the payment `UNKNOWN` and stores the matching `202`. Clients then stop
  getting `409`.
- The `202` body holds only what TX1 already saved, so the worker can rebuild exactly what the client may have seen. It
  has no `version` or `updated_at`.
- Rows expire after 7 days.

## 6. Data model

`ledger_go` and `ledger_java` are separate PostgreSQL 18 databases with the same ten tables. Names follow SD-44.
`payment_id`, `refund_id`, `attempt_ref` and `event_id` are UUIDv7. All other IDs are `bigint`.

| Table | Holds | Worth knowing |
|---|---|---|
| `merchant` | Seeded test merchants | Webhook URL and secret, `fee_bps`. *Not in SD-44.* |
| `account` | Ledger accounts, per merchant and currency | One `PSP_CLEARING` per PSP, one `MERCHANT_PAYABLE`, one `FEE_REVENUE`. **No balance column.** |
| `payment` | One checkout | `state`, `version`, `amount_minor`, `refunded_minor` |
| `refund` | One refund request | Own state, amount, and why it was declined. *Not in SD-44.* |
| `payment_attempt` | One call to a PSP | Key `attempt_ref`; `kind` (`CHARGE` or `REFUND`), `processor`, `state`, `next_inquire_at`, `resolved_at`, `settled_at` |
| `journal_txn` | One balanced posting | `kind`; `attempt_ref` is unique |
| `journal_entry` | Its legs | `signed_minor`: above zero is a debit, below zero a credit, zero is not allowed |
| `idempotency_key` | One client key | `request_hash`, `state`, stored status and body, `expires_at` |
| `outbox_event` | One webhook to send | `event_id`, payload, `attempts`, `next_attempt_at`, `status` |
| `recon_break` | One difference from the PSP's file | Type, both amounts, `owner`, `status`, `sla_due_at` |

A $100.00 capture with a 3 % fee, then a $20.00 refund:

| Posting | `PSP_CLEARING` | `MERCHANT_PAYABLE` | `FEE_REVENUE` | Sum |
|---|---|---|---|---|
| Capture | +10000 | −9700 | −300 | 0 |
| Refund | −2000 | +2000 | none | 0 |

**Rules the database enforces, in both databases**

1. **Every transaction balances.** A deferred constraint trigger on `journal_entry` checks at commit that each
   transaction has at least two entries, one currency, and `SUM(signed_minor) = 0`. A second one on `journal_txn`
   catches a transaction with no entries. PostgreSQL runs constraint triggers once per row, so this cost is part of the
   benchmark.
2. **The journal is append-only.** The service's role has no `UPDATE`, `DELETE` or `TRUNCATE` right on the journal
   tables, and a trigger rejects them as well.
3. **One live charge per payment.** A partial unique index on `payment_attempt(payment_id)` covers charges that are
   `ATTEMPTING`, `UNKNOWN` or `SUCCEEDED`. A second charge can't even be recorded.
4. **One posting per attempt.** `journal_txn.attempt_ref` is unique, so inquiry and reconciliation can't both post.
5. **Refunds stay under the cap.** `CHECK (refunded_minor BETWEEN 0 AND amount_minor)`.

**Keeping the schemas equal.** Go uses `goose` and Java uses Flyway, so there are two sets of migrations. The
end-to-end suite compares tables, columns, constraints, indexes and trigger bodies in both databases, and fails on any
difference.

**Reading a balance.** v1 sums the entries on each read, in one query with the page of entries. `as_of_entry_id` is the
highest entry that query saw. IDs are handed out before commit, so an entry with a lower ID can still appear a moment
later. The number is exact when nothing is in flight, and v2 must not treat it as a resume point (see
[ADR-0003](adrs/ADR-0003-skip-locked-outbox-and-v2-cdc-trigger.md)).

## 7. Refunds, webhooks, reconciliation

**Refunds** follow the checkout path, with one difference: TX1 reserves the amount.

```sql
UPDATE payment SET refunded_minor = refunded_minor + $2, version = version + 1
WHERE payment_id = $1 AND state = 'CAPTURED' AND amount_minor - refunded_minor >= $2;
```

No row changed means the refund is over the cap or the payment isn't captured, so the answer is `400`. Two racing
refunds are serialised by the row lock. The amount stays reserved while a refund is `UNKNOWN` and is given back if it is
declined or never sent. A refund always goes to the PSP that took the charge.

**Webhooks.** Every state after `CREATED` writes one `outbox_event` row, in the same commit as the change. Its payload is
the whole payment as it was at that commit, refunds included, so every commit that changes a refund also raises
`payment.version`. The poller then:

1. claims up to 50 due rows with `FOR UPDATE SKIP LOCKED`, moves `next_attempt_at` 30 s ahead, and commits;
2. sends them with no lock or connection held;
3. marks each one `DELIVERED`, or schedules a retry with growing delays.

After 12 failures a row becomes `PARKED`: kept, counted and available to resend. The poller selects by status, not by
"ID above the last one seen", because that would skip a row whose transaction commits late.

Every call carries `X-Webhook-Signature: t=<unix time>,v1=<hex HMAC-SHA256 of "t.body">`.

**Reconciliation.** `reconcile --processor psp-a --date 2026-12-25` loads the PSP's export into a temporary table and
joins it to `payment_attempt` on `attempt_ref`. An `UNKNOWN` attempt that is in the file is settled first: we post it as
a success for the amount we sent, and store a `MISSING_IN_LEDGER` break already marked as resolved. Then every attempt
is compared:

| File | Our attempt | Result |
|---|---|---|
| One line, same amount and currency | `SUCCEEDED` | Set `settled_at` |
| One line, other amount or currency | `SUCCEEDED` | `AMOUNT_DIFF` |
| Two or more lines | Any | `DUPLICATE_AT_PSP` |
| One line | None, `DECLINED` or `NOT_SENT` | `MISSING_IN_LEDGER` |
| No line after the settlement window | `SUCCEEDED` | `MISSING_AT_PSP` |
| No line after the settlement window | `UNKNOWN` | `DECLINED`: it never landed |

The settlement window is 3 days, as in SD-44. Tests shorten it. A unique key on PSP, date, `attempt_ref` and type makes
a second run harmless. `recon_break.attempt_ref` is not a foreign key, because the PSP can report a reference we have
never seen.

## 8. Resilience and runtime controls

**One deadline.** Each request has a single 2,000 ms deadline. Every hop gets `min(its cap, time left − reserve)`, and
nothing sets a timeout of its own. For a PSP call it covers the **whole exchange, body included**. When it passes, the
call is cancelled and its connection closed, so the permit is really free again.

**Separate limits for separate work.** Goroutines and virtual threads are both cheap enough to pile up until memory
runs out, so neither runtime protects us by itself. The limits are explicit, with SD-44's numbers for the PSP calls:

| Work | At once | Database connections | When full |
|---|---|---|---|
| Checkout and refund calls | 400 per PSP | 16 | Never wait. A new payment tries the other PSP, then gets `503`. A refund gets `503`. |
| Inquiry calls | 40 per PSP | 4, shared by all background work | Wait for the next poll |
| Webhook calls | 32 | the same 4 | Wait for the next poll |

Each kind of work has its own HTTP client pool too, so a slow merchant endpoint can't use up the PSP's connections.

**Sizing with Little's Law** (items in progress = arrival rate × time each one takes). The design rate is 250 payments
per second, which is what one SD-44 pod sends to one bank:

| Quantity | Calculation | Result |
|---|---|---|
| Busy checkout connections | 250/s × 0.030 s | 7.5, so the pool is 16 |
| The same, if a connection were held while the PSP is silent | 250/s × 1.53 s | 383, which is why we never do it |
| Waiting PSP calls, PSP answering in 300 ms | 250/s × 0.3 s | 75 |
| Waiting PSP calls, PSP silent | 250/s × 1.5 s | 375, so the limit is 400 |

**Circuit breaker**, one per PSP, for **new payments only**:

- Opens when at least half of the last 100 calls failed or took longer than 1,200 ms, once it has seen at least 20.
  "Failed" means `NOT_SENT` or `AMBIGUOUS`. Slow calls count because a silent PSP hurts long before it returns errors.
  Declines don't count, because the PSP is working.
- Stays open for 10 s, then lets 5 trial calls through.
- While `psp-a`'s breaker is open or its permits are gone, new payments go to `psp-b`. If neither can take the call, the
  answer is `503`.
- `UNKNOWN` attempts, inquiries and refunds stay with their PSP. **Moving an ambiguous charge to another PSP is how
  customers get charged twice.**

The two stubs exist for that last rule. With a single PSP there would be nowhere to fail over to, and the test would
prove nothing.

**`Retry-After` on a `503`** is configurable. Both services use the same settings and defaults, and refuse to start with a
value below 1:

| Setting | Default | Sent with |
|---|---|---|
| `RETRY_AFTER_PSP_UNAVAILABLE_SECONDS` | 10, the breaker's open time | `PSP_UNAVAILABLE` |
| `RETRY_AFTER_SERVICE_UNAVAILABLE_SECONDS` | 1 | `SERVICE_UNAVAILABLE` |

The defaults are starting points, not measurements. Load tests, in staging or production too if we get there, can show
better ones. The `409` for a key in use always says `1`.

## 9. PSP stub

The reasons are in [ADR-0002](adrs/ADR-0002-deterministic-psp-stub-and-stripe-adapter.md). The payment token selects
the behaviour, so a given request always gets the same result. There is no randomness.

| Token or setting | What the stub does | What the merchant sees |
|---|---|---|
| `tok_ok` | Charges after a configurable delay | `201` |
| `tok_decline` | Declines | `402` |
| `tok_silent_capture` | **Records the charge**, stays silent past our timeout, then drops the connection | `202`, then `CAPTURED` |
| `tok_late_capture` | Stays silent and records the charge 20 s later, after the first inquiry has already said "not found" | `202`, then `CAPTURED` |
| `tok_never` | Stays silent and never charges | `202`, then `DECLINED` |
| `tok_unmapped` | Returns a code no adapter knows | `202`, then resolved by inquiry |
| `tok_slow_body` | Records the charge, sends the headers at once and the body over 10 s | `202`, then `CAPTURED` |
| Outage mode, whole stub | Answers `503` before processing anything | `503`, then routed to `psp-b` |
| Silent mode, whole stub | Treats every charge like `tok_silent_capture`; still answers inquiries | `202`, then routed to `psp-b` |
| Settlement faults | Omits, repeats, alters or invents a line in the export | The four break types |

The stub also serves a settlement export for each day, as a CSV file. It keeps its own record of every charge and
refund. That record, not our database, is the referee for `[S1-no-double-charge]`.

`PSP_PROVIDER=stripe` and `PSP_PROVIDER=adyen` (built in M6, after the M3 report) swap in real PSP test-mode adapters
behind the same `ProcessorPort`. They are for manual verification and real-API contract checks only, never for CI, the
end-to-end suite or load tests. All three providers simulate `payment_token` without raw PANs:

| `PSP_PROVIDER` | Example `payment_token` sent to `POST /v1/payments` | What the adapter sends to the PSP | What it exercises |
|---|---|---|---|
| `stub` (default) | `tok_ok`, `tok_decline`, `tok_silent_capture`, … | `attempt_ref` and the token verbatim | Every fault, inquiry race and settlement break |
| `stripe` (M6-T1) | `pm_card_visa`, `pm_card_visa_chargeDeclined` | Stripe's prebuilt server-side test `PaymentMethod` ID on a `PaymentIntent` | Two-step create + store ID + confirm, refunds, inquiry by Stripe ID |
| `adyen` (M6-T2) | Vaulted `storedPaymentMethodId`, or symbolic `adyen_test_mc_ok`, `adyen_test_visa_declined` | `reference` = `attempt_ref`, plus `storedPaymentMethodId` or Adyen's `test_`-prefixed encrypted card wrapper | Enterprise PSP flow: `merchantReference`, async HMAC-signed PSP webhooks, Settlement Detail Report in `reconcile` |

## 10. Tests, metrics, benchmarks

**End-to-end suite.** One suite, written in Go, pointed at either service with `TARGET=go` or `TARGET=java`. It judges
results by three things: the HTTP answers, the stub's own record, and a read-only SQL audit of the ledger. Test names
carry the PRD's criterion, for example `FR1-AC4`.

**Load profiles** (`benchmarks/k6/`, identical for both services)

| Profile | Load | What it shows |
|---|---|---|
| Steady | 250/s for 10 min, PSP at 300 ms | Baseline latency, memory and GC |
| Idempotency storm | Each key sent by 10 clients within 50 ms, at least 15 collisions/s | No double charge; cost of the unique key |
| Hot-merchant flash sale | One merchant, load rising until a gate in ADR-0001 fails, with entry reads alongside | The highest sustained rate |
| Silent PSP | 250/s with 1 %, then 30 % of calls silent for 1,500 ms; then all of `psp-a`; then both PSPs | Bounded memory and pools; the breaker; no harm to payments on `psp-b` |
| Cold start | 20 container starts | Time to first ready answer; p99 in the first minute |

Each run records p50, p95, p99 and p99.9 latency, requests per second, error rate, container memory (RSS), GC pause
time and GC's share of CPU.

**Keeping the comparison fair**

1. One service at a time, on a freshly created database, with the same container limits: 1 vCPU with 512 MB, then
   256 MB.
2. PostgreSQL, the stubs and k6 have their own CPU limits, so they never compete with the service.
3. Requests arrive at a fixed rate whether or not earlier ones have finished. Otherwise a slow service would receive
   less load and look better than it is. A run with dropped iterations doesn't count.
4. The stub is load-tested alone first, at five times the design rate, to prove it isn't the bottleneck.
5. Warm-up is left out of the steady numbers and reported separately.
6. At least five runs per service, alternating. The report gives the median and the spread.
7. The report records the commit, image digests, runtime flags, host and date. Docker on macOS runs in a virtual
   machine, so absolute numbers from a laptop are only good for comparing the two services.

**Metrics** have the same names and histogram buckets in both services:
`payment_requests_total`, `payment_internal_overhead_seconds`, `psp_call_seconds`, `psp_calls_in_flight`,
`psp_unmapped_code_total`, `breaker_state`, `unknown_attempts`, `unknown_oldest_age_seconds`, `outbox_pending`,
`outbox_oldest_age_seconds`, `outbox_parked`, `recon_breaks_open`, `db_pool_in_use`.

`payment_internal_overhead_seconds` is the time from receiving the request to answering it, minus the PSP call. That call
is timed from handing the request to the HTTP client until the full answer arrives or the wait ends. The steady profile
gives a check from outside: its PSP delay is fixed, so the client's latency minus that delay should agree.

## 11. Evolution: v1 to v2

| Concern | v1 (active) | v2 (documented) | Start v2 when |
|---|---|---|---|
| Events | `outbox_event` polled with `SKIP LOCKED` | Debezium reads the write-ahead log into Kafka or Redpanda | More than 1,000 events/s sustained |
| Balances | Summed on read | `account_balance`, projected asynchronously with an `as_of_entry_id` watermark | Reads and writes of one merchant slow each other down: entry reads above 200 ms p99, or checkout overhead up 10 % while they run |
| Writes | One PostgreSQL per service | Shards keyed by `merchant_id`, with SD-44's extra bucket for a hot merchant | More than 1,200 commits/s sustained |
| Webhooks | One shared sender pool | A separate limit per merchant endpoint | One failing endpoint pushes other merchants' delivery above 5 s p99 |
| Reconciliation | Command run by hand | Scheduled service with break ageing and alerts | It has to run daily without anyone starting it |

- The rest of v1 stays as it is in v2: the inquiry worker inside the service, the PSP stub (plus the M6 Stripe and Adyen
  test-mode adapters), and the k6 comparison report.
- 1,000 events/s comes from SD-44, where it is illustrative. 1,200 commits/s comes from this project's brief; SD-44
  plans 2,000 for one primary. M3 replaces both with values measured on a named host. The 200 ms, 10 % and 5 s limits
  are proposals.
- At two commits per payment, 1,200 commits/s is about 600 payments per second.
- M5 builds the events row as a learning step, whether or not its trigger is met. See
  [ADR-0003](adrs/ADR-0003-skip-locked-outbox-and-v2-cdc-trigger.md#amendment-2026-12-28).
- A v2 step is built in both services or in neither. Otherwise the comparison stops being fair.
- `merchant_id` is already on every row that would move to a shard, so v1 doesn't block that step.

## 12. Connection to SD-44

[SD-44](https://github.com/nirmata78/design-room/tree/main/solutions/SD-44-payments-ledger) is the reference design for
a payment system with a double-entry ledger, at 10,000 payments per second. It picks Java 25 for its services and calls
Go "an equal". Its challenge 2 describes a fair way to compare the two, and says what it expects: "An expectation, not
a result." **payment-runtime-lab is that experiment,** run on a small but complete version of the design.

> This section follows SD-44 as of 25 December 2026, with versions V1–V3 and challenges 1–4. Older copies have five
> versions and six challenges.

**SD-44's experiment, step by step**

| SD-44, challenge 2 | Here |
|---|---|
| One contract, one PostgreSQL, one fake bank; 1 vCPU, 512 then 256 MB | §2, §9 and the fairness rules in §10 |
| Load that arrives on a schedule, even when replies are late | Steady profile |
| 1 % of calls slow, then all of Bank A; watch memory and Bank B | Silent-PSP profile |
| Raise the load until p99.9 breaks | Hot-merchant profile |
| Report the first minute separately | Cold-start profile |
| The rule: our own time stays inside 90 ms at p99.9 with a slow bank. If both hold it, the team's language wins. | The gates in [ADR-0001](adrs/ADR-0001-dual-runtime-go-vs-revolut-style-java.md) |

**What each SD-44 mechanism becomes here**

| SD-44 | Mechanism | In payment-runtime-lab | Shown by |
|---|---|---|---|
| V1 | Balanced, append-only journal in minor units | §6, rules 1 and 2 | SQL audit after every run |
| V1 | Insert-first key with a request hash | §5 | FR1-AC2, FR1-AC3; idempotency storm |
| V1 | Event row in the same commit | §7, polled where SD-44 uses Debezium | FR3-AC1 |
| V1 | No balance row to fight over | §6, summed on read; projector in v2 | Hot-merchant profile |
| Challenge 1 | Attempt first, `UNKNOWN`, inquiry, breaker for new traffic only | §3, §4, §8 | FR1-AC4, FR1-AC5 |
| Challenge 2 | One deadline for the whole exchange, permits per bank, "not sent" kept apart from "unknown" | §4, §8 | Silent-PSP profile |
| Challenge 3 | Reconciliation by `attempt_ref`, four break types | §7, as a command | FR4-AC1 to FR4-AC3 |
| Challenge 4 | Watch the money, not just the servers | §10 metrics and audit; no one-cent probe | `UNKNOWN` age, open breaks |
| Chapter 5 | One primary and a polled outbox, below 1,000 payments/s | This **is** lab v1 | The M3 report |

**Numbers in SD-44 that the lab can replace**

| SD-44 says, as an illustration | Lab measurement |
|---|---|
| Go starts faster and uses less memory; peak throughput is close | Everything listed in ADR-0001 |
| One pod takes about 500 payments/s | Highest sustained rate on 1 vCPU |
| A waiting call costs about 64 KB | Memory growth per waiting call, silent-PSP profile |
| Java fits in 512 MB with a 320 MB heap | Container memory, split into heap and everything else |
| One primary is planned at 2,000 commits/s, with 2 commits per payment | Commits per second and per payment. The lab has no standby, and its poller adds commits of its own; the report says so. |
| Polling the outbox adds 100–500 ms | Age of each event when it is sent |
| 99 % of `UNKNOWN`s resolve within 15 minutes | Time from `UNKNOWN` to a final state |

**Where the lab differs on purpose**

| SD-44 | payment-runtime-lab | Why |
|---|---|---|
| Separate services for payments, bank adapters, inquiry, webhooks and balances | One process per runtime | Fewer moving parts in the comparison |
| PostgreSQL 16, 64 shards, a standby for each primary | PostgreSQL 18, one database per service, no standby | Laptop scale. jOOQ 3.21's open-source edition supports PostgreSQL 18 and later. |
| Debezium, Kafka and a balance projector from V1; Spark for reconciliation | Poller, sum on read, SQL join | [ADR-0003](adrs/ADR-0003-skip-locked-outbox-and-v2-cdc-trigger.md) |
| Authorise, then capture or void; reversals; chargebacks | One charge, and refunds | Not in the lab's scope |
| A call that was never sent may go to another bank, as a new attempt | The other PSP is tried only before the attempt is written | One PSP call per request keeps the deadline simple |
| Settlement net of fees | Gross amounts | PRD assumption A6 |
| `recon_break.attempt_ref` is a foreign key | Plain column | Must hold references we have never seen |

**How evidence flows back**

1. payment-runtime-lab links to SD-44 here and in the README. That is in place.
2. SD-44 links back. This is still to do, in M3-T8. Its Markdown is generated, so the change goes in
   `video/src/gen.py`, in the `lab` note the generator already supports, followed by the `markdown` stage of
   `ref_solution.py`:

    ```python
    md = dsl.write_reference_markdown(
        ROOT / "SD-44_Payments_Ledger_Reference_Design.md",
        lab={"note": "Runnable version, in Go and Java 25: [payment-runtime-lab](https://github.com/nirmata78/payment-runtime-lab)."})
    ```

3. After M3, results replace the expectations in SD-44's `stack.json` (the `runtime` entry) and in the slides under
   `video/src/`. Those files also feed the video, so this step means rendering it again.
