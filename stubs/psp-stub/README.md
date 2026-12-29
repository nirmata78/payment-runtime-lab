# PSP stub

A payment processor that fails on request, always in the same way, and can say afterwards what it really did. The
`payment_token` of a charge selects the failure, or a [mode](#modes-put-adminmode) makes the whole stub fail.

- **Why it exists:** [ADR-0002](../../docs/adrs/ADR-0002-deterministic-psp-stub-and-stripe-adapter.md)
- **What the merchant sees for each token and mode:** [architecture §9](../../docs/architecture.md#9-psp-stub)

It is a small Go program that uses only the standard library.

## Run it

`make up` starts it twice, next to PostgreSQL:

| | From your machine | From another container |
|---|---|---|
| `psp-a` | `http://127.0.0.1:8091` | `http://psp-a:8080` |
| `psp-b` | `http://127.0.0.1:8092` | `http://psp-b:8080` |

Each one has its own record, in memory, so a restart empties it. `GET /healthz` answers `200` once it is up. There is no
authentication: keep both on `127.0.0.1`.

Without Docker, `go run .` in this folder starts one on `http://127.0.0.1:8080`. `make verify-stub` runs the tests, and
doesn't need Docker either.

## Charge: `POST /v1/charges`

```bash
curl http://127.0.0.1:8091/v1/charges -d '{
  "attempt_ref": "01a4c8ab-905c-7a11-8c3e-5b7f0e2d9a10",
  "payment_id": "01a4c8ab-905b-7507-9474-d484610abf46",
  "amount_minor": 5000,
  "currency": "USD",
  "payment_token": "tok_ok"
}'
# {"attempt_ref":"01a4c8ab-905c-7a11-8c3e-5b7f0e2d9a10","code":"captured","reference":"PR-…"}
```

All five fields are required, and no others are accepted. Both IDs are UUIDs in lower case.

| Token | Answer | The card is charged | An inquiry says |
|---|---|---|---|
| `tok_ok` | `captured`, after 300 ms | Right before the answer | `captured` |
| `tok_decline` | `declined`, after 300 ms | Never | `declined` |
| `tok_unmapped` | `912`, after 300 ms | Never | `declined` |
| `tok_silent_capture` | None. The connection drops after 5 s. | At once | `captured` |
| `tok_late_capture` | None. The connection drops after 5 s. | 20 s after the request | `not_found`, then `captured` |
| `tok_never` | None. The connection drops after 5 s. | Never | `not_found` |
| `tok_slow_body` | `captured`. The headers come at once, the body over 10 s. | At once | `captured` |

- **Hanging up changes nothing.** The stub finishes what it started, whether or not the caller is still there.
- **Duplicates are not removed.** Send the same `attempt_ref` twice, and the card is charged twice. That is how a retry
  that an HTTP client makes on its own becomes visible. Test for one with `tok_silent_capture`.
- **`912` is a decline that no adapter knows.** Don't add it to one.

## Refund: `POST /v1/refunds`

```bash
curl http://127.0.0.1:8091/v1/refunds -d '{
  "attempt_ref": "01a4c8ab-9060-7c1d-a2f3-6c8e1f3a0b21",
  "payment_id": "01a4c8ab-905b-7507-9474-d484610abf46",
  "amount_minor": 2000,
  "currency": "USD"
}'
# {"attempt_ref":"01a4c8ab-9060-7c1d-a2f3-6c8e1f3a0b21","code":"refunded","reference":"PR-…"}
```

These are the fields of a charge, without the token. `attempt_ref` is the refund's own. The answer comes after 300 ms,
and the money goes back right before it, whether or not the caller is still there.

- **`declined` means that this PSP never charged the payment.** So a refund sent to the wrong PSP is declined. To get a
  declined refund in a test, call `POST /admin/reset` after the charge.
- **Nothing else is checked.** A refund that is sent twice is made twice, and refunds can add up to more than the charge.
  Preventing that is the service's job, and the record shows whether it did.
- **For a refund without an answer,** use `silent` mode.

## Inquire: `GET /v1/attempts/{attempt_ref}`

The answer has the same form as for a charge or a refund, and comes at once.

| `code` | Meaning |
|---|---|
| `captured` | The card was charged. `reference` is the PSP's own ID for the charge. |
| `refunded` | The money went back. `reference` is the PSP's own ID for the refund. |
| `declined` | The PSP refused the charge or refund. No money moved, and none will. |
| `not_found` | The PSP has no record of this attempt. [It can still land](../../docs/architecture.md#4-outcomes-states-and-inquiry). |

## Settlement export: `GET /v1/settlements/{date}`

A CSV file for each day, in UTC, with one line for every charge and refund:

```bash
curl http://127.0.0.1:8091/v1/settlements/2026-12-28
# attempt_ref,kind,amount_minor,currency,reference,processed_at
# 01a4c8ab-905c-7a11-8c3e-5b7f0e2d9a10,charge,5000,USD,PR-…,2026-12-28T21:34:47.31887918Z
# 01a4c8ab-9060-7c1d-a2f3-6c8e1f3a0b21,refund,2000,USD,PR-…,2026-12-28T21:35:02.10465312Z
```

The charges come first, then the refunds, each oldest first. Refunds have positive amounts too: `kind` says which way
the money went. Today's file has everything up to now, and a day on which nothing happened has only the header.

`POST /admin/settlement-faults` makes one line of the file wrong:

```bash
curl http://127.0.0.1:8091/admin/settlement-faults -d '{
  "fault": "omit",
  "attempt_ref": "01a4c8ab-905c-7a11-8c3e-5b7f0e2d9a10"
}'
```

| Fault | What it does to the line of this attempt | [The break](../../docs/architecture.md#7-refunds-webhooks-reconciliation) it is for |
|---|---|---|
| `omit` | Leaves it out | `MISSING_AT_PSP` |
| `repeat` | Writes it twice | `DUPLICATE_AT_PSP` |
| `alter` | Adds 1 to `amount_minor` | `AMOUNT_DIFF` |
| `invent` | Adds one, for an attempt that has none: a charge of 1 in USD, made at the time of this request | `MISSING_IN_LEDGER` |

- **Only the file is wrong.** The record and the inquiries stay right.
- **An attempt can have one fault,** and it changes one line: the first, if the attempt was charged twice.
- **A fault that can't work gets a `400`,** for example `omit` for an attempt without a line, or `invent` for one with a
  line.

## Modes: `PUT /admin/mode`

A mode makes the whole stub fail, whatever the token says:

```bash
curl -X PUT http://127.0.0.1:8091/admin/mode -d '{"mode": "outage"}'
```

| Mode | Charges and refunds | Inquiries and the settlement export |
|---|---|---|
| `normal` | Work as described above | Work as described above |
| `outage` | `503` at once. Nothing is processed. | `503` at once |
| `silent` | Processed at once, but never answered. The connection drops after 5 s. | Work as described above |

A mode counts for the requests that come in after it was set. What the stub has already accepted, it finishes: a late
capture lands during an outage too. `/admin` and `/healthz` work in every mode.

## Status codes

| Status | Meaning |
|---|---|
| `200` | The PSP has answered. Read the `code`. |
| `204` | Done. Only requests to `/admin` get it. |
| `400` | The request is wrong. Its `code` is `invalid_request`, and `detail` says why. Nothing was processed. |
| `404` | The URL is wrong. An unknown attempt is a `200` with `not_found`, so the two can't be confused. |
| `503` | The PSP is down. Its `code` is `unavailable`. **The request was rejected before processing,** so it moved no money, and [the caller may count it as not sent](../../docs/architecture.md#4-outcomes-states-and-inquiry). |

## The record: `/admin`

| Request | What it does |
|---|---|
| `GET /admin/charges` | Lists every charge, oldest first. Filter with `?attempt_ref=…`, `?payment_id=…` or both. |
| `GET /admin/refunds` | The same for refunds |
| `PUT /admin/mode` | Sets the [mode](#modes-put-adminmode) |
| `POST /admin/settlement-faults` | Makes a line of the [settlement export](#settlement-export-get-v1settlementsdate) wrong |
| `POST /admin/reset` | Forgets everything: the record, the late captures that haven't landed yet, the mode and the faults. A request that is still running gets its answer, but the new record doesn't show it. |

```bash
curl 'http://127.0.0.1:8091/admin/charges?payment_id=01a4c8ab-905b-7507-9474-d484610abf46'
# {"charges":[{"reference":"PR-…","attempt_ref":"01a4c8ab-905c-7a11-8c3e-5b7f0e2d9a10",
#   "payment_id":"01a4c8ab-905b-7507-9474-d484610abf46","amount_minor":5000,"currency":"USD",
#   "charged_at":"2026-12-28T21:34:47.31887918Z"}]}
```

A refund has `refunded_at` instead of `charged_at`. The payment token is never stored or logged.

## Settings

Environment variables, read once at the start. Delays are written like `300ms` or `20s`.

| Variable | Default | What it sets |
|---|---|---|
| `STUB_ANSWER_DELAY` | `300ms` | How long `tok_ok`, `tok_decline`, `tok_unmapped` and refunds take to answer |
| `STUB_DROP_DELAY` | `5s` | How long a silent token, or `silent` mode, waits before it drops the connection |
| `STUB_LATE_CAPTURE_DELAY` | `20s` | When `tok_late_capture` charges, counted from the request |
| `STUB_SLOW_BODY_DURATION` | `10s` | How long `tok_slow_body` takes to send its body |
| `STUB_ADDR` | `127.0.0.1:8080`, or `:8080` in the image | Where it listens |

`make up` passes the delays on to both stubs, for example `STUB_LATE_CAPTURE_DELAY=2s make up`.
