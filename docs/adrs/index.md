# Decisions

Each record holds one decision, the options we rejected, and what would make us look again.

| ADR | Decision | Status |
|---|---|---|
| [0001](ADR-0001-dual-runtime-go-vs-revolut-style-java.md) | Build the service twice, in Go and in Spring-free Java 25 | Accepted |
| [0002](ADR-0002-deterministic-psp-stub-and-stripe-adapter.md) | A fault-injecting PSP stub for all tests, then Stripe and Adyen test-mode adapters | Accepted |
| [0003](ADR-0003-skip-locked-outbox-and-v2-cdc-trigger.md) | Poll the outbox in v1; add Kafka and a balance projector only on measured triggers | Accepted |
