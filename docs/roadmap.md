# Roadmap

Each task is one GitHub issue and one pull request. The issue holds the scope and the acceptance criteria; this page
shows the order. A task is ready when everything it depends on is closed.

**Who does what.** In M1 the author writes the contract, the schema and the payment logic. AI builds the stub, the Java
skeleton, webhooks and the end-to-end suite, so the author's code is judged by tests someone else wrote. In M2 the author
writes all the service's Go as guided tasks: AI prepares failing tests, the shape of the code and hints, and the author
makes the tests pass. The rules are in
[AGENTS.md](https://github.com/nirmata78/payment-runtime-lab/blob/main/AGENTS.md#guided-tasks). The author reviews
everything and merges it, except that CodeRabbit may squash-merge the author's own low-risk PRs that pass its automation.
Agents never merge. Tasks marked "contributor" are open to anyone:
[CONTRIBUTING.md](https://github.com/nirmata78/payment-runtime-lab/blob/main/CONTRIBUTING.md) says how to take one.

**How far ahead we plan.** M1 is specified in full. M2 and M3 are shorter and get updated before they start. M4 and M5
each begin with one planning task after the M3 report; M6 adds real Stripe and Adyen test-mode adapters after M3; and
M7 is an optional PCI token-vault learning step.

## M1 · Java service

OpenAPI contract, PSP stub and the Java 25 service.

**Done when:** `make verify-java` and `make test-e2e TARGET=java` pass in CI, covering every acceptance criterion in the PRD.

```mermaid
flowchart LR
    M1T1["M1-T1"]:::me
    M1T2["M1-T2"]
    M1T3["M1-T3"]
    M1T4["M1-T4"]
    M1T5["M1-T5"]
    M1T6["M1-T6"]:::me
    M1T7["M1-T7"]:::me
    M1T8["M1-T8"]:::me
    M1T9["M1-T9"]:::me
    M1T10["M1-T10"]
    M1T11["M1-T11"]:::me
    M1T12["M1-T12"]:::me
    M1T13["M1-T13"]:::me
    M1T14["M1-T14"]
    M1T15["M1-T15"]:::me
    M1T16["M1-T16"]:::me
    M1T17["M1-T17"]
    M1T3 --> M1T4
    M1T1 --> M1T5
    M1T1 --> M1T17
    M1T2 --> M1T6
    M1T5 --> M1T6
    M1T6 --> M1T7
    M1T3 --> M1T8
    M1T5 --> M1T8
    M1T7 --> M1T9
    M1T8 --> M1T9
    M1T2 --> M1T10
    M1T9 --> M1T10
    M1T10 --> M1T11
    M1T4 --> M1T12
    M1T10 --> M1T12
    M1T4 --> M1T13
    M1T11 --> M1T13
    M1T10 --> M1T14
    M1T10 --> M1T15
    M1T13 --> M1T16
    classDef me stroke-width:3px
```

Thick borders mark the author's tasks.

| Task | What | Who | Depends on |
|---|---|---|---|
| [M1-T1](https://github.com/nirmata78/payment-runtime-lab/issues/1) | Write the OpenAPI 3.1 contract | author | nothing |
| [M1-T2](https://github.com/nirmata78/payment-runtime-lab/issues/2) | Run PostgreSQL 18 with two databases and restricted roles in Compose | AI | nothing |
| [M1-T3](https://github.com/nirmata78/payment-runtime-lab/issues/3) | PSP stub: charges, inquiry and the referee's record | AI | nothing |
| [M1-T4](https://github.com/nirmata78/payment-runtime-lab/issues/4) | PSP stub: refunds, outage modes and the settlement export | AI | M1-T3 |
| [M1-T5](https://github.com/nirmata78/payment-runtime-lab/issues/5) | Java service skeleton, `make verify-java` and its CI job | AI | M1-T1 |
| [M1-T6](https://github.com/nirmata78/payment-runtime-lab/issues/6) | Create the ten-table schema with its database-enforced rules | author | M1-T2, M1-T5 |
| [M1-T7](https://github.com/nirmata78/payment-runtime-lab/issues/7) | Insert-first idempotency gate | author | M1-T6 |
| [M1-T8](https://github.com/nirmata78/payment-runtime-lab/issues/8) | PSP client: one deadline and three error classes | author | M1-T3, M1-T5 |
| [M1-T9](https://github.com/nirmata78/payment-runtime-lab/issues/9) | Checkout path: pay, and read a payment | author | M1-T7, M1-T8 |
| [M1-T10](https://github.com/nirmata78/payment-runtime-lab/issues/10) | End-to-end suite: harness and the first FR1 scenarios | AI | M1-T2, M1-T9 |
| [M1-T11](https://github.com/nirmata78/payment-runtime-lab/issues/11) | Inquiry worker: resolve every UNKNOWN | author | M1-T10 |
| [M1-T12](https://github.com/nirmata78/payment-runtime-lab/issues/12) | Permits, circuit breaker and the second PSP | author | M1-T4, M1-T10 |
| [M1-T13](https://github.com/nirmata78/payment-runtime-lab/issues/13) | Refunds | author | M1-T4, M1-T11 |
| [M1-T14](https://github.com/nirmata78/payment-runtime-lab/issues/14) | Signed webhooks from the outbox | AI | M1-T10 |
| [M1-T15](https://github.com/nirmata78/payment-runtime-lab/issues/15) | Account entries and derived balance | author | M1-T10 |
| [M1-T16](https://github.com/nirmata78/payment-runtime-lab/issues/16) | Reconciliation command | author | M1-T13 |
| [M1-T17](https://github.com/nirmata78/payment-runtime-lab/issues/45) | Ignore dots and underscores in the card-number check | contributor | M1-T1 |

## M2 · Go service

The Go service behind the same contract, plus the factory core.

**Done when:** The same suite passes for `TARGET=go`, and the two schemas are proven equal.

| Task | What | Who | Depends on |
|---|---|---|---|
| [M2-T1](https://github.com/nirmata78/payment-runtime-lab/issues/17) | Go service skeleton, `make verify-go` and its CI job | author, guided | M1-T1 |
| [M2-T2](https://github.com/nirmata78/payment-runtime-lab/issues/18) | Go migrations and the schema-parity test | author, guided | M1-T6, M2-T1 |
| [M2-T3](https://github.com/nirmata78/payment-runtime-lab/issues/19) | Go PSP client: context deadlines and no hidden retry | author, guided | M1-T3, M2-T1 |
| [M2-T4](https://github.com/nirmata78/payment-runtime-lab/issues/20) | Go idempotency gate and checkout path | author, guided | M2-T2, M2-T3 |
| [M2-T5](https://github.com/nirmata78/payment-runtime-lab/issues/21) | Go inquiry worker and refunds | author, guided | M2-T4 |
| [M2-T6](https://github.com/nirmata78/payment-runtime-lab/issues/22) | Go permits, circuit breaker and the second PSP | author, guided | M2-T4 |
| [M2-T7](https://github.com/nirmata78/payment-runtime-lab/issues/23) | Go webhooks and account entries | author, guided | M2-T4 |
| [M2-T8](https://github.com/nirmata78/payment-runtime-lab/issues/24) | Go reconciliation command | author, guided | M2-T5 |
| [M2-T9](https://github.com/nirmata78/payment-runtime-lab/issues/25) | Run the full suite on both services in CI | AI | M2-T5, M2-T6, M2-T7, M2-T8 |
| [M2-T10](https://github.com/nirmata78/payment-runtime-lab/issues/26) | Port the AI factory core from the profile repo | author | M1-T5 |

## M3 · Comparison report

Complete failure matrix, load tests and the report.

**Done when:** PRD §7: no S1, S2 or S3 violation after any load test, and the report is published with its commands, commits, host and date.

| Task | What | Who | Depends on |
|---|---|---|---|
| [M3-T1](https://github.com/nirmata78/payment-runtime-lab/issues/27) | Prove the metrics are equal in both services | AI | M2-T9 |
| [M3-T2](https://github.com/nirmata78/payment-runtime-lab/issues/28) | k6: steady and idempotency-storm profiles, and `make bench-compare` | AI | M3-T1 |
| [M3-T3](https://github.com/nirmata78/payment-runtime-lab/issues/29) | k6: hot-merchant, silent-PSP and cold-start profiles | AI | M3-T2 |
| [M3-T4](https://github.com/nirmata78/payment-runtime-lab/issues/30) | Load-test the PSP stub alone | AI | M1-T4 |
| [M3-T5](https://github.com/nirmata78/payment-runtime-lab/issues/31) | Complete the failure matrix | author | M2-T9 |
| [M3-T6](https://github.com/nirmata78/payment-runtime-lab/issues/32) | Run the full comparison, with three Java collectors | author | M3-T3, M3-T4, M3-T5 |
| [M3-T7](https://github.com/nirmata78/payment-runtime-lab/issues/33) | Write the Go and Java comparison report | author | M3-T6 |
| [M3-T8](https://github.com/nirmata78/payment-runtime-lab/issues/34) | Feed the results back to SD-44 | author | M3-T7 |

## M4 · GCP with Terraform

One service on Cloud Run and Cloud SQL, private, created on demand and destroyed afterwards.

**Done when:** A documented command creates it, a smoke test passes, and another removes everything.

| Task | What | Who | Depends on |
|---|---|---|---|
| [M4-T1](https://github.com/nirmata78/payment-runtime-lab/issues/35) | Plan the GCP deployment | author | M3-T7 |

## M5 · Kafka learning step

Debezium and Kafka or Redpanda in place of the polled outbox, in both services.

**Done when:** FR3 still passes with the new path, the poller still works as the fallback, and the trade-offs are written down.

| Task | What | Who | Depends on |
|---|---|---|---|
| [M5-T1](https://github.com/nirmata78/payment-runtime-lab/issues/36) | Plan the Debezium and Kafka step | author | M3-T7 |

## M6 · Real PSP adapters

Stripe and Adyen test-mode adapters behind `ProcessorPort`, in both services, using non-PAN test tokens only.

**Done when:** Both services charge, decline, refund and inquire against Stripe (`pm_card_*`), and charge, verify async
HMAC webhooks and reconcile a Settlement Detail Report against Adyen (`merchantReference` = `attempt_ref`).

| Task | What | Who | Depends on |
|---|---|---|---|
| [M6-T1](https://github.com/nirmata78/payment-runtime-lab/issues/37) | Stripe test-mode adapter (`PSP_PROVIDER=stripe`) | author | M3-T7 |
| [M6-T2](https://github.com/nirmata78/payment-runtime-lab/issues/39) | Adyen test-mode adapter, inbound webhooks and settlement report (`PSP_PROVIDER=adyen`) | author | M6-T1 |

## M7 · PCI token vault (optional)

An isolated Cardholder Data Environment (CDE) token vault and detokenizing egress proxy, as a learning step, so a
single PSP-agnostic `tok_vault_...` token can fail over between Stripe and Adyen without either payment service ever
seeing a PAN or CVV.

**Done when:** Neither payment service, database nor log receives CHD/SAD, CVV is purged immediately post-authorisation,
and a vault-tokenized payment can be routed through either real PSP test-mode path.

| Task | What | Who | Depends on |
|---|---|---|---|
| [M7-T1](https://github.com/nirmata78/payment-runtime-lab/issues/40) | Plan and build an isolated PCI token vault and detokenizing proxy | author | M6-T2 |

## Later, optional

- A Spring Boot build of the same contract, after M3. It needs its own ADR.
