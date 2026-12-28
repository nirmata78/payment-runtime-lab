# ADR-0002: A fault-injecting PSP stub for all tests, Stripe test mode for a smoke check

**Status:** Accepted 2026-12-28 · **Date:** 2026-12-25

## Context

The promises that matter most, `[S1-no-double-charge]` and `[L2-every-unknown-resolves]`, are only at risk when the PSP
misbehaves. The worst case is a PSP that charges the card and never answers. To test that, we need a PSP that does it
on request, every time, and that can tell us afterwards what it really charged.

A public sandbox can't do this. Stripe also discourages load tests against its sandbox, because the limits there are
lower than in production. It recommends a configurable mock that simulates realistic delays instead.

## Decision

1. **`stubs/psp-stub` is the only PSP used by the end-to-end suite and the load tests.** It is a small Go program with
   its own state. It runs twice, as `psp-a` and `psp-b`.
2. **The same input always gives the same behaviour.** The payment token selects it, and a few admin settings cover
   outages, silence, delay and settlement faults. There is no randomness. Load tests mix tokens in fixed proportions.
3. **The stub is the referee.** It records every charge and refund it makes, with our `attempt_ref` and payment ID.
   Tests count charges there, not in our own database.
4. **Both services call it through one `ProcessorPort`:** `charge`, `refund`, `inquire`, `fetch_settlement`. An adapter's
   main job is to sort each answer into success, `DECLINED`, `NOT_SENT` or `AMBIGUOUS`.
5. **`PSP_PROVIDER=stripe` selects a Stripe test-mode adapter.** It is run by hand to check that our port fits a real
   API. It is never used in CI, the end-to-end suite or load tests, and it needs a test key from the environment. It is
   optional and comes after M3, because no acceptance criterion depends on it.

The full list of behaviours is in [architecture §9](../architecture.md#9-psp-stub).

**Three behaviours go beyond the brief.** The brief's silent mode records the charge before dropping the connection, so
the first inquiry always finds it. That never tests the harder question: when is "not found" final?

- `tok_late_capture` stays silent and records the charge 20 s later: after the first inquiry, at 15 s, but before "not
  found" becomes final, at 30 s. A service that trusts the first "not found" closes the payment while the customer is
  still about to be charged.
- `tok_never` stays silent and never charges. It proves that such a payment does end up `DECLINED`, not stuck.
- `tok_slow_body` sends its headers at once and the body over 10 s. This is the failure in SD-44's challenge 2: on Java
  25, a client timeout that looks correct never fires, because it ends with the headers.

**What the Stripe adapter must do differently**

- **Inquiry needs Stripe's own ID.** Stripe's search is not meant for reading what was just written, so we can't rely on
  finding a payment by our `attempt_ref`. The adapter creates the PaymentIntent, saves its ID, and only then confirms
  it. An inquiry is then a direct read by ID.
- **Never "inquire" by sending the charge again.** With the same idempotency key this looks safe, but if the first
  request never arrived, the repeat makes the charge. The key also protects us for a limited time only: Stripe may
  remove it after 24 hours.
- **There is no settlement export.** `fetch_settlement` reports "not supported", and reconciliation isn't run against
  Stripe.

## Options considered

| Option | Why not |
|---|---|
| Stripe test mode for everything | It can't charge silently on request, its sandbox limits would shape our load results, internet delays add noise, and CI would need a secret |
| `stripe-mock` | Keeps no state, so it can't remember a charge for a later inquiry or a settlement file |
| WireMock | Good for fixed answers. Here the stub must keep consistent charges, inquiries and exports under load, which is easier to trust as a small program than as scripted responses |
| Toxiproxy in front of a simple stub | Can cut a connection but doesn't know whether a charge was made. It can still be added for network faults. |

## Consequences

- **Good:** each failure is one request away and repeats exactly, on any machine, with no account or network.
- **Good:** `[S1-no-double-charge]` is judged by a party that doesn't share our bugs.
- **Risk:** the stub only fails in ways we thought of. The Stripe smoke check covers part of this gap, on the normal
  path and declines.
- **Risk:** a slow stub would distort the benchmark. It is load-tested alone first, at five times the design rate.
- **Cost:** a small service to maintain, with its own tests.

**Look again when** a real PSP fails in a way the stub can't reproduce. Add that behaviour to the list first, then fix
the services.

## Sources

Read on 2026-12-25.

- Stripe: [load testing](https://docs.stripe.com/rate-limits) · [idempotent requests](https://docs.stripe.com/api/idempotent_requests) · [search](https://docs.stripe.com/search)
- [stripe-mock](https://github.com/stripe/stripe-mock): "stripe-mock is stateless"
- [SD-44 reference design](https://github.com/nirmata78/design-room/tree/main/solutions/SD-44-payments-ledger), as of 2026-12-25: challenges 1 and 2, and the unmapped code in challenge 4
