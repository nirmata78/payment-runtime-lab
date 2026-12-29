# payment-runtime-lab documentation index

Start here, then open only the pages your task needs. [AGENTS.md](AGENTS.md#read-what-your-task-needs) maps each kind of
change to its section. Every Markdown page in the repo is listed below; `make verify-docs` fails if one is missing.

| Tier | Meaning | `doc-sync` |
|---|---|---|
| `intent` | Says what should be true, and outranks the code | Reports a mismatch, never rewrites the page |
| `derived` | Describes the code | Rewrites it to match the code |
| `generated` | Written by a tool | Never edits it; run the tool |

If a page's tier is unclear, it is `intent`.

## Product and plan

- [README](README.md) `intent` — What the lab is, repository layout, quickstart.
- [Product requirements](docs/prd.md) `intent` — Promises, API behaviour, acceptance criteria and targets.
- [Roadmap](docs/roadmap.md) `intent` — Milestones, tasks and their order.
- [Docs site home](docs/index.md) `intent` — Landing page of the published site.

## Architecture and decisions

- [Architecture](docs/architecture.md) `intent` — Checkout path, states, data model, limits, PSP stub, tests, v1 to v2.
- [Decision index](docs/adrs/index.md) `intent` — Every ADR and its status.
- [ADR-0001](docs/adrs/ADR-0001-dual-runtime-go-vs-revolut-style-java.md) `intent` — Build the service twice, in Go and Java 25.
- [ADR-0002](docs/adrs/ADR-0002-deterministic-psp-stub-and-stripe-adapter.md) `intent` — A PSP stub for all tests, then Stripe and Adyen.
- [ADR-0003](docs/adrs/ADR-0003-skip-locked-outbox-and-v2-cdc-trigger.md) `intent` — Poll the outbox in v1; Kafka only on measured triggers.

The API contract, [`api/v1/openapi.yaml`](api/v1/openapi.yaml), is `intent` too: it is written by hand, before the code.

## Working in the repo

- [CONTRIBUTING.md](CONTRIBUTING.md) `intent` — How to claim an issue, check your work and get it merged.
- [AGENTS.md](AGENTS.md) `intent` — Hard rules, commands, documentation protocol and handoff format.

## Lessons

- [The database in seven lessons](lessons/schema/README.md) `derived` — How to start, check an exercise and make the videos.
- [Lesson 1](lessons/schema/lesson-1.md) `derived` — One payment, one table: entities, types, money, `NOT NULL`, `CHECK`.
- [Lesson 2](lessons/schema/lesson-2.md) `derived` — Merchants and accounts: relationships, foreign keys, test data.
- [Lesson 3](lessons/schema/lesson-3.md) `derived` — Attempts and refunds: states, partial unique index, conditional update.
- [Lesson 4](lessons/schema/lesson-4.md) `derived` — The journal: double entry, balances, rounding.
- [Lesson 5](lessons/schema/lesson-5.md) `derived` — Rules at the commit: deferred triggers, append-only tables, rights.
- [Lesson 6](lessons/schema/lesson-6.md) `derived` — Idempotency keys and the outbox: `ON CONFLICT`, `SKIP LOCKED`.
- [Lesson 7](lessons/schema/lesson-7.md) `derived` — Reconciliation, the final ERD, and the way from here to issue #6.

## Services and tools

- [Java service](services/payment-java/README.md) `derived` — How to run and check it, its settings, packages and JSON.
- [PSP stub](stubs/psp-stub/README.md) `derived` — Its API, what each token and mode does, the settlement export, the record and the settings.

The Go service, the end-to-end suite and the load profiles get a `derived` README beside their code too, listed here by
the pull request that adds it.
