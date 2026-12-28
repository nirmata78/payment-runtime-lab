# payment-runtime-lab · Product requirements

> What we build and why. How it is built is in [`architecture.md`](architecture.md). Why it is built that way
> is in [`adrs/`](adrs/index.md).

**Status:** accepted · **Updated:** 2026-12-28

## 1. What this is

payment-runtime-lab takes a card payment for a merchant, charges it once through an outside processor (PSP), and
records it in a double-entry ledger that always balances.

We build the same product twice, in Go and in Java 25, behind one API contract. Both builds face the same
correctness tests, the same injected failures and the same load. That answers two questions:

1. **Is it correct?** Does it keep its promises when the PSP goes silent, when clients retry all at once, or
   when a process dies halfway through?
2. **What does the runtime cost?** When both builds are equally correct, how do they differ in latency,
   memory, garbage-collection pauses and start-up time on the same small container?

The design comes from SD-44 in design-room. SD-44 explains the mechanisms, gives illustrative numbers, and describes
this same Go and Java experiment without having run it. This repo builds the mechanisms and measures the numbers. The
mapping is in [architecture §12](architecture.md#12-connection-to-sd-44).

| Who | What they need |
|---|---|
| Merchant backend | Pay, refund, read a payment, receive signed webhooks |
| Finance operator | Compare our books with the PSP's settlement file and work through the differences |
| Auditor | Explain any balance from the entries behind it |
| Engineer choosing a runtime | A fair comparison they can repeat |

## 2. Core invariants

| ID | Promise | It is broken when |
|---|---|---|
| `[S1-no-double-charge]` | One checkout causes at most one charge at the PSP, whatever retries, crashes or timeouts happen. The same holds for each refund. | The PSP's own record shows two charges for one payment |
| `[S2-ledger-always-balances]` | Every committed journal transaction sums to zero in minor units. Entries are never changed or deleted. | Any transaction has a non-zero sum, or a stored entry changes |
| `[S3-no-lost-event]` | Every state a payment or refund moves to is delivered to the merchant's webhook at least once. If the endpoint keeps failing, the event is parked where an operator can see it and resend it. | A committed change has no delivered, pending or parked event |
| `[L1-answer-within-deadline]` | Every checkout is answered within 2,000 ms at p99: with a decision, an explicit `UNKNOWN`, or a `503` that means this request charged nothing. | The answer is late or missing |
| `[L2-every-unknown-resolves]` | Every `UNKNOWN` reaches a final state, through inquiry or the settlement file. | An `UNKNOWN` outlives the settlement window |

S1–S3 are safety rules: one violation fails the build or the benchmark run. When promises compete, the order is
S1, S2, S3, L1, L2. A fast answer never justifies a double charge.

## 3. Functional requirements

FR numbers follow SD-44, so the two documents can be read side by side.

### FR1 · Pay: `POST /v1/payments`

The merchant sends `merchant_id`, `amount_minor` (an integer), `currency` (ISO-4217) and an opaque
`payment_token` (a non-sensitive surrogate token from upstream tokenization, never a raw card number). The
`Idempotency-Key` header is required. The answer comes back in the same request.

| Situation | Answer | What happens to the key |
|---|---|---|
| The PSP confirms the charge | `201`, `CAPTURED` | Answer stored |
| The PSP declines it | `402`, `DECLINED` | Answer stored |
| The outcome is ambiguous: timeout, dropped connection, PSP error, or a code we don't know | `202`, `UNKNOWN`, with `attempt_ref` | Answer stored |
| Same key, same payload, first request still running | `409` with `Retry-After: 1` | Unchanged |
| Same key, same payload, first request finished | The stored answer, with `Idempotency-Replayed: true` | Unchanged |
| Same key, different payload | `422` | Unchanged |
| No key, malformed body, unknown merchant, bad amount or currency | `400` | Not used |
| This request sent nothing to the PSP, because it is down or we are shedding load | `503` with `Retry-After` | Not used up |

"Same payload" is decided by a SHA-256 fingerprint of the request's meaning, so whitespace and field order don't
matter.

**A retry must use the same key.** That is safe after any answer, for 7 days. After that the key is forgotten, and
using it again is a new checkout that can charge again, just like a new key.

**Why `202 UNKNOWN` exists.** A timeout does not say whether the customer was charged. Calling it a failure invites
a retry and a second charge. Calling it a success ships goods nobody paid for. Saying "we don't know yet" is the
only honest answer, and it tells the merchant to wait instead of paying again.

Accepted when:

- **FR1-AC1** A fractional, string, zero or negative amount, or a PAN-shaped `payment_token`, gets `400`, and the PSP is
  not called.
- **FR1-AC2** 20 simultaneous requests with one key cause exactly one charge. The other 19 get `409` or a replay.
- **FR1-AC3** A key reused with another amount gets `422`, and the PSP is not called.
- **FR1-AC4** The PSP captures and never answers: the client gets `202` in time, the payment later becomes
  `CAPTURED`, and the PSP holds exactly one charge.
- **FR1-AC5** The process is killed after the charge and before it is recorded: the payment still resolves, with
  one charge.
- **FR1-AC6** A replay has the same status and body as the first answer, plus the replay header.

**Errors.** Every `400`, `404`, `409`, `422` and `503` has an RFC 9457 `application/problem+json` body with a stable
`code`, for example `IDEMPOTENCY_KEY_REUSED` or `PAN_NOT_ALLOWED`. A `402` is a payment result, so it returns the
declined payment instead.

### FR2 · Adjust: `POST /v1/payments/{id}/refunds`

A merchant refunds all or part of a captured payment. A refund has its own `Idempotency-Key` and follows the same
key rules and the same `402`, `202` and `503` answers as FR1.

- The cap is checked before the PSP is called. Refunds, including those still `UNKNOWN`, never add up to more than
  the captured amount.
- A refund adds a new balanced journal transaction. The original capture is never touched.
- A successful refund returns `201` with `refund_id`, `txn_id` and `remaining_minor`.
- A refund above the remaining amount gets `400` with code `REFUND_EXCEEDS_REMAINING`. A refund on a payment that isn't
  captured gets `400` with code `PAYMENT_NOT_REFUNDABLE`.

Accepted when:

- **FR2-AC1** Refunding 2000 of 5000 leaves `remaining_minor` 3000 and the capture's entries unchanged.
- **FR2-AC2** Two simultaneous refunds of 3000 on a 5000 payment: exactly one succeeds.
- **FR2-AC3** An `UNKNOWN` refund keeps its amount reserved until it is resolved.

### FR3 · Notify: signed webhooks

Payment and refund changes are sent to the merchant's endpoint after checkout has answered, never during it. Each
call is signed with HMAC-SHA256 over a timestamp and the body.

Delivery is at least once and may be out of order. Each event therefore carries an `event_id` for removing
duplicates and the payment's version for ignoring stale news.

Accepted when:

- **FR3-AC1** The process is killed right after the commit: the event is still delivered.
- **FR3-AC2** An endpoint that fails twice and then accepts gets the same `event_id` each time.
- **FR3-AC3** An endpoint that takes 5 s to answer does not slow checkout down.

### FR4 · Reconcile: our books against the PSP's

A batch run matches each line of the PSP's settlement export to our `payment_attempt` by `attempt_ref`. Every
difference becomes a typed `recon_break` record with an owner:

| Break | Meaning |
|---|---|
| `MISSING_AT_PSP` | We recorded a charge or refund. The PSP's file doesn't have it. |
| `MISSING_IN_LEDGER` | The PSP's file has it. Our ledger doesn't. |
| `AMOUNT_DIFF` | Both have it, with different amounts or currencies. |
| `DUPLICATE_AT_PSP` | The PSP's file has it more than once. |

**Why match line by line.** Two errors of opposite sign cancel out in a daily total. Amount and time don't identify
a payment either: two $9.99 charges in the same second look the same.

Accepted when:

- **FR4-AC1** A file with one injected fault of each type produces exactly those four breaks.
- **FR4-AC2** Running the same file twice adds nothing.
- **FR4-AC3** A payment still `UNKNOWN` that appears in the file becomes `CAPTURED`, with balanced entries.

### FR5 · Explain: `GET /v1/payments/{id}` and `GET /v1/accounts/{id}/entries`

- The payment view shows status, amounts, refunds and attempt references. It is where a merchant follows up a `202`.
- The account view lists entries, newest first and in pages, with a balance and `as_of_entry_id`.
- The balance is always derived from entries. No stored balance is ever the source of truth.
- An unknown ID gets `404`.

Accepted when:

- **FR5-AC1** With no payment in flight, the balance equals the sum of all entries up to `as_of_entry_id`.

## 4. Non-functional targets

These are targets. Nothing here is measured until the M3 report.

| Dimension | Target | How it is judged |
|---|---|---|
| Checkout latency | p99 ≤ 2,000 ms | Load generator, from the client's side |
| Internal overhead | p99 ≤ 90 ms of our own time, excluding the wait for the PSP | Server-side metric, defined identically in both builds |
| Double charges | 0, with at least 15 concurrent duplicate retries per second | The PSP stub's own record of charges |
| Silent PSP (no answer for 1,500 ms) | Memory and database connections stay bounded. Extra load is refused at once, not queued. Payments through a healthy PSP are not slowed down. | Degradation load test |
| `UNKNOWN` resolution | 99 % within 15 minutes | Time from `UNKNOWN` to a final state |
| Benchmark parity | Same contract, data rules, limits and load for Go and Java, in containers with 1 vCPU and 256–512 MB RAM | Side-by-side report |

## 5. Non-goals

- **Cardholder data (PCI DSS CDE scope).** The payment services never accept, store or log raw card numbers (PAN),
  expiry dates or sensitive authentication data (CVV/CVC, PIN, track or 3DS secrets). Card capture and tokenization live
  upstream in PSP client SDKs or an isolated token vault (explored separately as an optional learning milestone, M7).
  The check at the door catches accidental leaks. It accepts every canonical UUID, so it would miss a card number
  deliberately packed inside one.
- **Currency conversion.** Every payment stays in one currency.
- **Spring Framework, Hibernate or JPA.** The Java build exists to show what Java costs without them.
- **Parts of SD-44 left out of v1:** separate authorise, capture and void; chargebacks; the finance endpoint
  `POST /v1/adjustments`; the synthetic one-cent probe.
- **Merchant sign-up, fraud scoring, payouts.**
- **Production use.** This is a lab, and it describes no company's real system.

## 6. Assumptions

The brief left these open. The author confirmed all nine on 2026-12-28. Changing one means changing both builds.

| # | Assumption | Why it matters |
|---|---|---|
| A1 | A replay returns the first answer, even if that was `202` and the payment has since been captured. The current state comes from `GET`. | Replays stay predictable |
| A2 | Keys are kept for 7 days, as in SD-44. After that a key can be used again, and can charge again. | Storage stays bounded. The settlement window, 3 days, fits inside it. |
| A3 | Merchants, accounts, fee rates and webhook secrets are seeded test data. | No sign-up API to build |
| A4 | Callers are not authenticated in v1. `merchant_id` comes from the request, as in SD-44. Any deployment is private, and Google IAM decides who may call it. | Never expose the lab to the internet |
| A5 | The platform fee is a per-merchant rate, rounded down to the minor unit. It is not returned on a refund. | Both builds must post the same entries |
| A6 | Settlement amounts are gross. PSP fees are not modelled. | `AMOUNT_DIFF` means the gross amounts differ |
| A7 | "Not found" from the PSP is final only 30 s after we sent the call. | A slow request can still land after our timeout |
| A8 | The design rate is 250 payments per second per service, which is what one SD-44 pod sends to one bank. | Every pool and limit is sized from it; M3 checks it |
| A9 | `409` and `422` are used only for idempotency. Refund rule violations are `400` with their own `code`. | A `409` or `422` always means the key; the `code` tells refusals apart |

## 7. v1 is done when

1. Both builds pass the same end-to-end suite, including every acceptance criterion above.
2. After every load test, an audit finds no S1, S2 or S3 violation.
3. The Go and Java comparison report is published with the commands, commits, environment and date behind it.
