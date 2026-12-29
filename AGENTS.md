# AGENTS.md

Rules for any coding agent, and any person, working in this repo. `CLAUDE.md` imports this file.

**payment-runtime-lab** is one payment service built twice, in Go and in Spring-free Java 25, and compared under the same
contract, database rules, failures and load.

**Stage: `v1`. Status: M1 approved.** Follow `docs/roadmap.md`; the Java service is a skeleton, and the Go service
doesn't exist yet.

## Read what your task needs

`DOCUMENTATION.md` lists every page and its owner. This table maps a change to the section to read.

| You are about to… | Read |
|---|---|
| Change behaviour, a status code or a target | `docs/prd.md` |
| Touch checkout, states or idempotency | `docs/architecture.md` §3–§5 |
| Change the schema, refunds, webhooks or reconciliation | `docs/architecture.md` §6–§7 |
| Change a timeout, limit, pool or the breaker | `docs/architecture.md` §8 |
| Work on the stub, tests, metrics or benchmarks | `docs/architecture.md` §9–§10 |
| Touch PCI boundaries, tokens or real PSP adapters | `docs/architecture.md` §2, §9, and `docs/adrs/` |
| Add Kafka, a balance table, shards or a scheduler | `docs/architecture.md` §11. That is v2: stop and ask, unless the issue is in M5. |
| Pick or plan a task | `docs/roadmap.md`, then the GitHub issue |
| Ask "why not X?" | `docs/adrs/` |

If two sources disagree, the order is: hard rules below, ADRs, `docs/prd.md`, `docs/architecture.md`, code comments. Report the
conflict. Don't pick a side silently.

## Hard rules

1. **Money is an integer** in minor units with an ISO-4217 code: `int64` in Go, `long` in Java. Never a float or decimal.
2. **The journal is append-only.** Never `UPDATE` or `DELETE` `journal_entry` or `journal_txn`. Correct a mistake with a
   new balanced transaction.
3. **Idempotency is insert-first.** Never `SELECT`, then `INSERT`. The unique key decides who wins.
4. **Commit `payment_attempt` before calling the PSP.** Every time, refunds included.
5. **`AMBIGUOUS` is not a failure.** Never send that charge or refund again, not even through an HTTP client's automatic
   retry, and never move it to another PSP. Record `UNKNOWN`, answer `202`, and inquire by `attempt_ref`.
6. **One commit** holds the state change, journal entries, stored answer and `outbox_event`.
7. **No network call inside a transaction,** and no database connection held while waiting for the PSP.
8. **One deadline per request.** Each hop gets `min(its cap, time left − reserve)`, response body included. Never add a
   separate timeout.
9. **No Spring, Hibernate or JPA** in `services/payment-java`, not even as an indirect dependency.
10. **Contract first.** Change `api/v1/openapi.yaml`, then the services. Never edit generated code.
11. **Keep the services equal.** A change to behaviour, schema, limits or metric names lands in both, or the handoff says
    which one is behind. Don't copy code structure from one language to the other.
12. **Never write a number you didn't measure** without calling it a target or an estimate. A measurement comes with its
    command, commit, host and date.
13. **Never weaken a test to make it pass.** A failing invariant test is a finding.
14. **Stay out of PCI card-data scope.** Never accept, store or log a PAN, expiry or CVV/SAD, and never persist or log
    `payment_token`: hold it in memory for the single `charge` call only, and reject PAN-shaped digit strings with `400`.
    A canonical UUID is the one exception. Digits in it that look like a PAN are almost always chance. We accept the
    unlikely case of a card number packed inside a UUID on purpose.
15. **A migration on `main` never changes.** Don't edit, rename or delete it, in either service. Every schema change is
    a new file with the next number (`V00N__*.sql` in Java), with no "down" script: correct a mistake with another
    migration.

## Verification commands

Only `verify-docs`, `verify-contract`, `verify-stub`, `verify-java`, `up` and `down` exist today. Until another target lands, say "not available yet" instead of inventing a substitute.

| Command | What it proves | Arrives in |
|---|---|---|
| `make verify-docs` | The docs site builds with no broken page link or anchor, and `DOCUMENTATION.md` lists every page | Now |
| `make verify-contract` | The OpenAPI file is valid, its examples match their schemas, and every FR1 and FR2 answer has one | Now |
| `make up` | PostgreSQL, both PSP stubs and the Java service start, and both application roles can connect. `make down` deletes them and their data. | Now |
| `make verify-stub` | The PSP stub behaves as documented | Now |
| `make verify-java` | Java service: format, lint and unit tests, plus the ban in rule 9. The database tests come with the schema. | Now |
| `make verify-go` | Go service: format, lint, unit and database tests | M2 |
| `make test-e2e` | The shared suite against `TARGET=go` or `TARGET=java` | M1 (Java), M2 (Go) |
| `make bench-compare` | All load profiles on both services, then the comparison report | M3 |

`make up`, the database tests and the end-to-end suite need Docker. If it isn't running, they were **not run**. Never
report them as passed.

## Working on a task

- Each task is one GitHub issue and one pull request, with `Closes #n` in its body. The issue holds the scope and the
  acceptance criteria.
- `owner:me` issues belong to the author; AI helps only when asked, or as described in Guided tasks. An AI worker takes only an `owner:ai` issue whose blockers are all closed, and
  works in its own git worktree.
- Issues labelled `good first issue` or `help wanted` are for outside contributors; [CONTRIBUTING.md](CONTRIBUTING.md)
  has the steps. A contributor's own agent may work on one once the contributor has claimed it. The author's AI workers
  don't take them.
- Only the author merges, except that CodeRabbit may squash-merge the author's own low-risk PRs that pass its automation.
  Agents never merge.
- Do one approved task at a time, then stop. Don't start the next because it looks related.
- Name tests after what they prove, for example `FR1-AC4` or `S2-ledger-always-balances`.
- If a task is unclear, contradicts a document or needs something out of scope, stop and ask.
- A decision that changes the architecture needs a new ADR with the next free number.
- Commit, push or open a pull request only when asked.
- **Reply to every review comment in its own thread, before the merge.** Say what you changed and in which commit, or why
  you changed nothing. Then read the reviewer's answer and reply to that too: a thread can be marked as resolved and
  still end with an objection. A finding that is only in the review text has no thread, so answer it in a comment on the
  pull request.

## Documentation protocol

The skills come from the `pragmatic-codewiki` plugin, enabled in `.claude/settings.json`. If Claude Code doesn't offer
them, run `claude plugin install pragmatic-codewiki@dev-standards --scope project`. Without the plugin, do the same steps
by hand.

- **While you code, don't update `derived` pages.** The code still moves. Read whatever you need.
- **`intent` pages come first, not last.** The contract (rule 10), a new ADR or an approved change to the PRD or
  architecture lands before the code that follows it. `api/v1/openapi.yaml` is `intent` too: it is written by hand.
- **Before a pull request is opened or marked ready, run `/pragmatic-codewiki:doc-sync`** on the finished branch. Put its
  result in the `Docs:` line of the handoff. "No impact" is a normal answer. CI rejects an empty line, except on drafts.
- **Never edit an `intent` page to match the code.** Report the mismatch and let the author decide. One exception: update
  statements about what exists today, such as "no service code yet" or a command's "Arrives in", when your task makes
  them wrong.
- **List a new page in `DOCUMENTATION.md`** with its tier, in the same pull request. Pages under `docs/` also go in the
  `nav` of `mkdocs.yml`.
- **At the end of each milestone, run `/pragmatic-codewiki:doc-audit`.** It finds drift that no single branch caused, and
  changes nothing.

## Guided tasks

Issues labelled `mode:guided` exist so that the author learns by writing the code. AI prepares; the author implements.

**AI delivers a draft pull request with:**

1. Tests for every acceptance criterion. They compile, and fail for the right reason: the missing behaviour.
2. The shape of the code: packages, types, signatures and wiring. Bodies return a "not implemented" error.
3. `HINT` comments where a decision has to be made. A hint names the concept, the trap and what to read. It doesn't
   contain the answer.
4. A learning note in the pull request description, with small runnable snippets. They show the technique on an
   unrelated example, never on this task's code.

**Then AI stops.**

- Never write or push the implementation, even if it is one line, unless the author asks for that exact part.
- When the author is stuck, help in steps: a question, then a pointer, then a snippet on another example.
- If a test is wrong, fix the test and say why. Rule 13 still holds.
- When the tests pass, review the author's code for correctness and for how a Go engineer would write it.
- `HINT` comments are removed before the merge. `main` never contains a failing test or an unfinished body.

## Handoff format

End every task with this, and keep the headings:

```text
Task:          M1-T9, checkout path
Changed:       files or areas, one line each
Invariants:    which of S1–S3, L1–L2 this touches, and the test that covers each
Verified:      command → result, copied from the output
Not verified:  what you didn't run, and why
Parity:        Go and Java equal / Java behind on …
Docs:          doc-sync → pages updated and conflicts found / no impact, and why
Deviations:    anything that differs from the docs, and why
Next:          the next task, or the decision you need
```
