# payment-java

The payment service in Java 25, without Spring. So far it is a skeleton: it starts, reports its health and its metrics,
and reads and writes the contract's JSON. It takes no payments and has no database yet.

- **What it will do:** [product requirements](../../docs/prd.md) and [architecture](../../docs/architecture.md)
- **Why Java without Spring, and why these JVM flags:** [ADR-0001](../../docs/adrs/ADR-0001-dual-runtime-go-vs-revolut-style-java.md)

## Run it

`make up` starts it in Docker with 1 CPU and 512 MB, on `http://127.0.0.1:8082`. Without Docker, `./gradlew run` in this
folder starts it on the same address, with the JVM's default flags. That needs JDK 25; Gradle comes with the repo.

| Request | Answer |
|---|---|
| `GET /healthz` | `200` once it is up |
| `GET /metrics` | The JVM's memory, garbage collection and CPU, as text for Prometheus |

| Environment variable | Default | In the Docker image |
|---|---|---|
| `HTTP_HOST` | `127.0.0.1` | `0.0.0.0` |
| `HTTP_PORT` | `8082` | `8082` |
| `JDK_JAVA_OPTIONS` | None | `-Xmx320m -XX:+UseZGC -XX:+UseCompactObjectHeaders` |

Every request runs on its own virtual thread. On `SIGTERM` the service refuses new connections and gives the requests
that are still running 5 s to finish.

## Check it

`make verify-java` checks the format, runs the linter ([Error Prone](https://errorprone.info), every warning is an
error) and runs the tests. `./gradlew spotlessApply` formats the code. These tests guard a rule of the repo:

| Test | Fails when |
|---|---|
| `ArchitectureTest` | A dependency points outwards |
| `BannedDependenciesTest` | A dependency brings Spring, Hibernate or JPA, even indirectly or only for compiling |
| `ContractModelsTest` | A model can't hold an example of the contract, or writes it differently |
| `StrictJsonTest` | A body that breaks the contract is accepted, or an error repeats what was sent |

## Where things go

Dependencies point inwards, from the top of this table to the bottom:

| Package | Holds | May use |
|---|---|---|
| `Main`, `Settings` | The wiring: every object is created in `Main` and passed to constructors | Everything |
| `adapter` | HTTP; later also SQL and the PSP client | `application`, `domain`, libraries |
| `application` | Use cases, and the ports they need | `domain`, libraries |
| `domain` | The rules of payments, refunds and the ledger | Only the JDK |

## JSON

- **The models are generated** from [`api/v1/openapi.yaml`](../../api/v1/openapi.yaml) on every build, and not
  committed. [`openapi/model.mustache`](openapi/model.mustache) turns each schema into a record or an enum. To change a
  model, change the contract.
- **Handlers use `StrictJson`,** never Javalin's `ctx.bodyAsClass()`, which is turned off. Jackson's defaults would read
  `50.75` as 50 and `"5000"` as 5000.
- **An error never repeats what was sent.** It could be a card number.
