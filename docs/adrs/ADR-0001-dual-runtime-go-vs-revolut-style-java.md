# ADR-0001: Build the service twice, in Go and in Spring-free Java 25

**Status:** Accepted 2026-12-28 · **Date:** 2026-12-25

## Context

SD-44 picks Java 25 for its payment services: virtual threads, Javalin, jOOQ and objects wired by hand. It calls Go "an
equal" and describes an experiment to compare the two. It expects Go to start faster and use less memory, with about
the same throughput, and is open about the status of that: "An expectation, not a result." This repo runs the experiment.

A payment service mostly waits. The PSP may take 1,500 ms, and our own work should stay under 90 ms. Raw speed
therefore matters little. What can matter is how each runtime behaves while hundreds of requests wait on a small
container: memory per waiting request, slow outliers caused by garbage collection, and start-up time.

**What "Revolut-style" means here.** Java without Spring or an ORM: jOOQ and Flyway on PostgreSQL, plain blocking code,
and objects wired by hand. It is our shorthand for a style. Revolut's public job adverts mention PostgreSQL, jOOQ,
Flyway and a "minimalist approach" to external frameworks. We found no public statement that they avoid Spring, and
nothing here describes their internal systems.

## Decision

Build the same service twice, against one contract and the same database rules. Java comes first, in M1, because it is
the author's stronger language: M1 can then be about payment correctness, and M2 about Go.

| Part | `payment-go` | `payment-java` |
|---|---|---|
| Runtime | Go 1.27 | Java 25 LTS |
| HTTP | `net/http` | Javalin 7 on Jetty 12, one virtual thread per request |
| HTTP client for the PSP | `net/http` | the JDK's `java.net.http` |
| SQL | `sqlc` with `pgx/v5` and its pool | jOOQ with HikariCP |
| Migrations | `goose` | Flyway |
| Wiring | By hand in `main` | By hand, through constructors |
| Deadlines | `context.WithTimeout` | An explicit deadline object passed to every call |
| Metrics | Prometheus client | Micrometer with Prometheus |
| Memory at 512 MB | `GOMEMLIMIT` at 90 % of the limit | SD-44's plan: `-Xmx320m -XX:+UseZGC -XX:+UseCompactObjectHeaders` |

Both use **PostgreSQL 18**. jOOQ 3.21's open-source edition lists 18 as its lowest supported version, and both services
must run on the same database.

**Java web layer: options**

| Option | For | Against | Result |
|---|---|---|---|
| **Javalin 7 on Jetty 12** | A thin layer on a proven server. Virtual threads are one setting. No container, no annotations. | Small ecosystem; we wire everything ourselves | **Chosen** |
| Helidon SE 4 (Níma) | Its web server was written for virtual threads | On Java 25 we would be on the 4.x maintenance line. Helidon 27 needs Java 27 and replaces SE with "Helidon Core", so we would learn an API that is on its way out. | Named alternative; look again at the next Java LTS |
| Spring Boot 4 | What most Java teams run; the largest ecosystem | Its container, proxies and auto-configuration would blur a runtime comparison. The PRD rules it out. | Rejected here; a third build would make a good follow-up |

**Runtime settings that need care on 1 vCPU**

- **The collector must be set explicitly.** With one CPU, JDK 25 picks the Serial collector by default (checked on
  25.0.3). `-XX:+UseZGC` is enough to get generational ZGC: the other mode was removed in JDK 24, and the old
  `ZGenerational` flag is ignored.
- **ZGC is a bet on this box, not a safe default.** It keeps pauses short by working while requests run, and here both
  share one CPU. It also can't use compressed object pointers, so the same objects take more heap.
- **The heap must be set explicitly.** By default the JVM takes 25 % of memory, which is 128 MB in a 512 MB container.
- **Virtual threads and JDBC fit together on Java 25.** Since JDK 24, blocking inside `synchronized` no longer ties up
  the underlying thread.
- **Go follows the CPU limit but not the memory limit.** Since Go 1.25, `GOMAXPROCS` respects the container's CPU limit.
  `GOMEMLIMIT` has no default and must be set.

So that Java isn't judged by one flag, M3 runs `payment-java` with ZGC, G1 and Serial. SD-44 asks for the same check
against G1. The report's Java column uses ZGC, this ADR's choice. If another collector does better, it gets its own
column.

## The metrics that decide

**First, gates.** A build that fails one is not ranked, however fast it is:

- no violation of S1, S2 or S3 in any run;
- at 250 payments per second, checkout p99 within 2,000 ms;
- our own overhead within 90 ms, at p99 in the steady profile (the PRD's target) and at p99.9 with a silent PSP (SD-44's
  rule);
- no out-of-memory kill at 512 MB.

**Then, differences large enough to matter.** Anything smaller counts as a tie:

| Metric | Measured in | A real difference is |
|---|---|---|
| Overhead p99 | Steady profile | 10 ms or more. Next to a PSP call of up to 1,500 ms, nobody notices less. |
| Highest sustained rate | Hot-merchant profile | 20 % or more |
| Container memory | Steady and silent-PSP profiles | 2× or more |
| p99.9 latency, GC pauses, GC share of CPU | Silent-PSP profile | 50 ms or more at p99.9, explained by the GC figures |
| Time to first ready answer | Cold-start profile | 1 s or more |

**How we will read the result**

- **Both pass, and overhead, rate and p99.9 are ties:** SD-44 is right that they are equals. The team's language wins.
- **One leads only on memory or start-up:** that matters for many small replicas or scaling from zero, and hardly
  otherwise. SD-44 prices 256 MB more on 20 pods at 5 GB in total, "not a reason to rewrite a ledger".
- **One loses clearly on overhead, rate or p99.9:** that is the finding, and SD-44's runtime card should change.
- **Java can't run in 256 MB:** the report states the smallest size that works. That is a cost, not a disqualification.

These thresholds are our judgement, written down before the first run so that the result can't shape the rule. Changing
one after M3 starts needs a new ADR.

## Consequences

- **Good:** the comparison covers a realistic service with a database and failures, not a "hello world".
- **Good:** two independent builds of one contract expose vague requirements early.
- **Cost:** every feature is built and maintained twice.
- **Risk:** the second build may copy the shape of the first. Parity is required for behaviour and schema only, and
  reviewers should reject Go that reads like translated Java.
- **Risk:** the result holds for this workload and container size, not for "Go versus Java" in general. The report must
  say so.

**Look again when** the next Java LTS arrives, or M3 shows ties on every metric. In that case, stop maintaining two.

## Sources

Read or run on 2026-12-25.

- [SD-44 reference design](https://github.com/nirmata78/design-room/tree/main/solutions/SD-44-payments-ledger), as of 2026-12-25: chapter 2, V1's runtime card, challenge 2
- [Javalin documentation](https://javalin.io/documentation): Jetty 12, virtual threads setting
- [Helidon repository](https://github.com/helidon-io/helidon) and [InfoQ on Helidon 27](https://www.infoq.com/news/2026/10/helidon-27-released): Java versions, "Helidon Core"
- [JEP 490](https://openjdk.org/jeps/490): one ZGC mode · [JEP 491](https://openjdk.org/jeps/491): virtual threads and `synchronized` · [JEP 519](https://openjdk.org/jeps/519): compact object headers · [JEP 523](https://openjdk.org/jeps/523): why small machines got Serial before JDK 27
- [Go 1.25 release notes](https://go.dev/doc/go1.25): `GOMAXPROCS` in containers · [`runtime/debug`](https://pkg.go.dev/runtime/debug): memory limit default
- [jOOQ support matrix](https://www.jooq.org/download/support-matrix): PostgreSQL versions
- Revolut [Core Platform](https://www.revolut.com/en-US/careers/position/cbaeedab-30bf-465d-b0b5-9f83af7bad1c/) and [Backend](https://revolut.com/careers/position/backend-software-engineer-java-530d3bfd-bdca-4390-8f8a-bc88ddc1eb51/) job adverts, seen as search excerpts
