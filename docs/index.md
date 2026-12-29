# payment-runtime-lab

One payment service, built twice: in idiomatic Go and in Spring-free Java 25. Both get the same API contract, database
rules, injected failures and load. The lab asks whether both stay correct when things go wrong, and what the choice of
runtime really costs.

!!! note "Status: M1 in progress. The Java service starts, but takes no payments yet"
    The contract is
    [`api/v1/openapi.yaml`](https://github.com/nirmata78/payment-runtime-lab/blob/main/api/v1/openapi.yaml). Every performance figure on this site is a target or an estimate until the M3 report.

| Read | For |
|---|---|
| [Product requirements](prd.md) | What we build and why: promises, API behaviour, targets |
| [Architecture](architecture.md) | How: checkout path, data model, limits, tests, benchmarks |
| [Decisions](adrs/index.md) | Why it is built this way, and what we rejected |
| [Roadmap](roadmap.md) | Milestones, tasks and their order |

Source, issues and milestones: [nirmata78/payment-runtime-lab](https://github.com/nirmata78/payment-runtime-lab).
