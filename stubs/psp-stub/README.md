# PSP stub

A payment processor that fails on request, always in the same way, and can say afterwards what it really charged. The
`payment_token` of a charge selects the failure.

- **Why it exists:** [ADR-0002](../../docs/adrs/ADR-0002-deterministic-psp-stub-and-stripe-adapter.md)
- **What the merchant sees for each token:** [architecture §9](../../docs/architecture.md#9-psp-stub)

It is a small Go program that uses only the standard library. Refunds, the outage and silent modes and the settlement
export arrive with [M1-T4](https://github.com/nirmata78/payment-runtime-lab/issues/4).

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

## Inquire: `GET /v1/attempts/{attempt_ref}`

The answer has the same form as for a charge, and comes at once.

| `code` | Meaning |
|---|---|
| `captured` | The card was charged. `reference` is the PSP's own ID for the charge. |
| `declined` | The card was not charged, and won't be. |
| `not_found` | The PSP has no record of this attempt. [It can still land](../../docs/architecture.md#4-outcomes-states-and-inquiry). |

## Status codes

| Status | Meaning |
|---|---|
| `200` | The PSP has answered. Read the `code`. |
| `400` | The request is wrong. Its `code` is `invalid_request`, and `detail` says why. Nothing was charged. |
| `404` | The URL is wrong. An unknown attempt is a `200` with `not_found`, so the two can't be confused. |

## The record: `/admin`

| Request | What it does |
|---|---|
| `GET /admin/charges` | Lists every charge, oldest first. Filter with `?attempt_ref=…`, `?payment_id=…` or both. |
| `POST /admin/reset` | Forgets everything, including late captures that haven't landed yet. Answers `204`. |

```bash
curl 'http://127.0.0.1:8091/admin/charges?payment_id=01a4c8ab-905b-7507-9474-d484610abf46'
# {"charges":[{"reference":"PR-…","attempt_ref":"01a4c8ab-905c-7a11-8c3e-5b7f0e2d9a10",
#   "payment_id":"01a4c8ab-905b-7507-9474-d484610abf46","amount_minor":5000,"currency":"USD",
#   "charged_at":"2026-12-28T21:34:47.31887918Z"}]}
```

The payment token is never stored or logged.

## Settings

Environment variables, read once at the start. Delays are written like `300ms` or `20s`.

| Variable | Default | What it sets |
|---|---|---|
| `STUB_ANSWER_DELAY` | `300ms` | How long `tok_ok`, `tok_decline` and `tok_unmapped` take to answer |
| `STUB_DROP_DELAY` | `5s` | How long a silent token waits before it drops the connection |
| `STUB_LATE_CAPTURE_DELAY` | `20s` | When `tok_late_capture` charges, counted from the request |
| `STUB_SLOW_BODY_DURATION` | `10s` | How long `tok_slow_body` takes to send its body |
| `STUB_ADDR` | `127.0.0.1:8080`, or `:8080` in the image | Where it listens |

`make up` passes the delays on to both stubs, for example `STUB_LATE_CAPTURE_DELAY=2s make up`.
