# payment-runtime-lab

One payment service, built twice: in idiomatic Go and in Spring-free Java 25. Both get the same API contract, the same
database rules, the same injected failures and the same load. The lab asks two questions. Do both stay correct when
things go wrong? And what does the choice of runtime really cost?

📖 **Docs site:** <https://nirmata78.github.io/payment-runtime-lab/>

> **Status: M1 in progress. The API contract and the PSP stub are done. The Java service starts, but takes no payments
> yet.** Every performance figure in this repo is a target or an estimate until the M3 report.

## What it does

A merchant sends a payment. The service charges the card once through an outside processor (PSP) and records the money
in a double-entry ledger that always balances. The hard part is everything that can go wrong in between:

- **The PSP goes silent.** It may or may not have charged the card. The service answers `202 UNKNOWN` in time, then
  finds out. It never charges again on a guess.
- **The client retries at the same moment.** A unique key in the database picks one winner, so there is one charge.
- **The process dies halfway.** The attempt was saved before the call, and the event is saved with the ledger entry, so
  nothing is lost.
- **The PSP's books disagree with ours.** Reconciliation matches them line by line and gives every difference a type and
  an owner.

## Architecture

```mermaid
flowchart LR
    merchant(["Merchant app"])
    hook(["Merchant webhook"])

    subgraph sut ["Under test, one at a time: 1 vCPU, 256–512 MB"]
        go["<b>payment-go</b><br/>net/http, pgx, sqlc"]
        java["<b>payment-java</b><br/>Javalin 7, jOOQ, HikariCP"]
    end

    godb[("ledger_go<br/>PostgreSQL 18")]
    javadb[("ledger_java<br/>PostgreSQL 18")]

    subgraph psp ["Fault-injecting PSP stub"]
        pspa["psp-a<br/>primary"]
        pspb["psp-b<br/>backup, new payments only"]
    end

    merchant -- "pay, refund, read" --> sut
    go --> godb
    java --> javadb
    sut -- "charge, refund, inquire" --> psp
    sut -. "signed webhooks, after checkout" .-> hook
```

Both services implement one contract, `api/v1/openapi.yaml`. The end-to-end suite and the k6 load profiles drive either
one from the outside, unchanged.

## Where this comes from

payment-runtime-lab is the runnable version of SD-44, *Payment processing & double-entry ledger*, from
[design-room](https://github.com/nirmata78/design-room). SD-44 is the
[reference design](https://github.com/nirmata78/design-room/blob/main/solutions/SD-44-payments-ledger/SD-44_Payments_Ledger_Reference_Design.md)
for 10,000 payments per second. It picks Java 25, calls Go "an equal", and describes how to compare them fairly. About
the outcome it says: "An expectation, not a result." This repo builds the small-scale form of that design and runs the
experiment.

[Architecture §12](docs/architecture.md#12-connection-to-sd-44) maps each SD-44 mechanism to the code and test that will show
it, lists where the two differ on purpose, and explains how measurements flow back.

## Repository layout

```text
payment-runtime-lab/
├── docs/                    published at nirmata78.github.io/payment-runtime-lab
│   ├── prd.md               what we build and why: promises, API behaviour, targets
│   ├── architecture.md      how: checkout path, data model, limits, benchmarks, v1 → v2
│   ├── roadmap.md           milestones, tasks and their order
│   └── adrs/                decisions, with the options we rejected
├── DOCUMENTATION.md         index of every page, and who owns it: people or the code
├── CONTRIBUTING.md          how to claim an issue, check your work and get it merged
├── AGENTS.md                rules and commands for contributors, human or AI
├── CLAUDE.md                imports AGENTS.md
├── api/v1/openapi.yaml      the one API contract
├── services/
│   ├── payment-go/          net/http, pgx, sqlc, goose
│   └── payment-java/        Javalin 7, jOOQ, HikariCP, Flyway
├── stubs/psp-stub/          the PSP that fails on request
├── tests/e2e/               one black-box suite for both services
├── benchmarks/k6/           one set of load profiles for both services
├── deploy/                  Docker Compose, container limits, database set-up
├── lessons/schema/          the database in seven lessons: videos, exercises and checks
└── scripts/                 the documentation checks behind `make verify-docs`
```

The folders `services/payment-go/`, `tests/` and `benchmarks/` are empty for now.

## Quickstart

**Today** there are docs, an API contract, an empty database, the [PSP stub](stubs/psp-stub/README.md) and the skeleton
of the [Java service](services/payment-java/README.md). `make docs-serve` shows the docs at <http://127.0.0.1:8000>, and
`make verify-contract` lints the contract (it needs Go). `make up` starts PostgreSQL on `127.0.0.1:5432`, the stub twice,
on `127.0.0.1:8091` and `127.0.0.1:8092`, and the Java service on `127.0.0.1:8082` (it needs Docker). Read
[`docs/prd.md`](docs/prd.md), then [`docs/architecture.md`](docs/architecture.md).

**From M1**, these commands are the plan. You will need Docker, `make`, JDK 25, and Go 1.27
for the contract linter, the PSP stub and the end-to-end suite. M2 adds `sqlc` and `goose`, and M3 adds k6.

```bash
docker compose -f deploy/compose.yaml up -d    # PostgreSQL, both PSP stubs, the services

curl -i http://localhost:8082/v1/payments \
  -H 'Idempotency-Key: demo-1' -H 'Content-Type: application/json' \
  -d '{"merchant_id": 42, "amount_minor": 5000, "currency": "USD", "payment_token": "tok_silent_capture"}'
# 202 UNKNOWN: the stub charged the card and never answered. Ask again in a minute:
curl http://localhost:8082/v1/payments/<payment_id>    # CAPTURED, charged once
```

The Go service listens on 8081 and the Java service on 8082.

| Command | What it does | Arrives in |
|---|---|---|
| `make verify-contract` | Lint the API contract | Now |
| `make verify-stub` | Check the PSP stub | Now |
| `make verify-java` | Check the Java service | Now |
| `make up` | Start PostgreSQL with both databases, the two PSP stubs and the Java service, and wait until they are healthy | Now |
| `make down` | Stop them and delete their data | Now |
| `make verify-go` | Check the Go service | M2 |
| `make test-e2e TARGET=java` | Run the shared suite against one service | M1 |
| `make bench-compare` | Run every load profile on both and write the report | M3 |

## Milestones

| | Delivers |
|---|---|
| **M1** | OpenAPI contract, PSP stub, Java 25 service |
| **M2** | Go service, passing the same suite |
| **M3** | Complete failure matrix, load tests, Go and Java comparison report |
| **M4** | One service on GCP with Terraform, private and on demand |
| **M5** | Debezium and Kafka instead of the polled outbox, as a learning step |
| **M6** | Stripe and Adyen test-mode adapters behind `ProcessorPort` |
| **M7** | *(Optional)* Isolated PCI token vault and detokenizing proxy, as a learning step |

Tasks and their order are in the [roadmap](docs/roadmap.md).

## Decisions

- [ADR-0001](docs/adrs/ADR-0001-dual-runtime-go-vs-revolut-style-java.md): why build it twice, and which measurements decide
- [ADR-0002](docs/adrs/ADR-0002-deterministic-psp-stub-and-stripe-adapter.md): why a stub comes first, followed by
  Stripe and Adyen test-mode adapters in M6
- [ADR-0003](docs/adrs/ADR-0003-skip-locked-outbox-and-v2-cdc-trigger.md): why v1 polls its outbox, and what would justify
  Kafka

The scale figures are estimates for a design exercise. They are not any company's numbers, and this is not any company's
design.

## Contributing

Contributions are welcome. Issues labelled
[`good first issue`](https://github.com/nirmata78/payment-runtime-lab/contribute) or
[`help wanted`](https://github.com/nirmata78/payment-runtime-lab/labels/help%20wanted) are open to anyone, and
[CONTRIBUTING.md](CONTRIBUTING.md) explains how to claim one, check your work and get it merged.

## Licence

[MIT](LICENSE)
