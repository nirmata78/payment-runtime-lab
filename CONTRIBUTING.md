# Contributing

Thanks for taking a look. payment-runtime-lab builds one payment service twice, in Go and in Java 25, and compares the
two. Most of it is still to be built. This page says what is open to you, how to check your work and how it gets merged.

## Find something to do

| Label | Who takes it |
|---|---|
| [`good first issue`](https://github.com/nirmata78/payment-runtime-lab/contribute) | Anyone. Small, and explained for someone new to the repo. |
| [`help wanted`](https://github.com/nirmata78/payment-runtime-lab/labels/help%20wanted) | Anyone. |
| `owner:me` | The author, who writes these by hand to learn from them. Please don't open a pull request for one. |
| `owner:ai` | The author's AI workers. |

Questions and review comments are welcome on every issue and pull request.

**Found something else?** A typo or a broken link can go straight to a pull request. For anything bigger, open an issue
first and wait for an answer, so you don't build something that can't be merged. The [PRD](docs/prd.md#5-non-goals) lists
what the lab leaves out on purpose, and the [ADRs](docs/adrs/index.md) record the decisions already made.

## Claim an issue

Comment on it, and the author assigns it to you. That way two people don't build the same thing. A claim lapses after
14 days without a draft pull request or a comment. You don't have to explain, and you can claim it again.

## Set up

You need Git, `make`, Python 3 and Go 1.27. On Windows, use WSL. Fork the repo, clone your fork, and check that both
commands pass before you change anything:

```bash
make verify-docs        # builds the docs site and checks the page index
make verify-contract    # lints the API contract; the first run builds the linter, which takes a few minutes
```

For the Java service you also need JDK 25, and `make verify-java` checks your change. More commands arrive with the
code. [AGENTS.md](AGENTS.md#verification-commands) lists them and says which exist today.

## Make the change

The [hard rules](AGENTS.md#hard-rules) in AGENTS.md apply to people as well as coding agents. These come up most often:

- **Do what the issue says, and no more.** If it's unclear or contradicts a document, ask in the issue.
- **Contract first.** A change in the API's behaviour starts in `api/v1/openapi.yaml`.
- **Keep the two services equal.** A change in behaviour lands in both, or your pull request says which one is behind.
- **No real data.** Never put a real card number, token, password or customer's details in an issue, a test or a commit.
  `4111 1111 1111 1111` is a public test number.
- **No invented numbers.** A measurement comes with its command, commit, host and date. Anything else is called a target
  or an estimate.
- **Never weaken a test to make it pass.**

## Open a pull request

1. **One issue, one pull request,** from a branch in your fork.
2. **Start the title and the commit messages with the task,** for example
   `M1-T17: ignore dots and underscores in the card-number check`.
3. **Fill in the template.** [AGENTS.md](AGENTS.md#handoff-format) has an example.

   | Line | What to write |
   |---|---|
   | `Closes #` | The issue number. Delete the line if there is no issue. |
   | `Task`, `Changed` | The task, then the files or areas you changed, one line each |
   | `Verified` | Each command you ran and its result, copied from the output |
   | `Not verified` | What you didn't run, and why |
   | `Docs` | The pages you updated, or `no impact` and why. CI fails if this line is empty. |
   | `Invariants`, `Parity`, `Deviations`, `Next` | `not applicable`, if they don't apply |

4. **Let the checks run.** Those that GitHub marks as required must pass. Until your first pull request is merged, the
   author has to approve each run, so it may not start at once. `coderabbit-reviewed` stays red until CodeRabbit has
   reviewed your last push, which can take an hour or more.
5. **Answer the review.** CodeRabbit, an AI reviewer, comments on every pull request. Reply to every comment in its own
   thread: say what you changed, or why you disagree. Every conversation has to be resolved before the merge.
6. **The author reviews and merges,** squashing your commits into one.

## Using AI

You may use AI tools, and you are still the author: read every line, run the checks yourself and be ready to explain the
change. Claim the issue before your agent starts, and have it read [AGENTS.md](AGENTS.md).

## Licence

By contributing, you agree that your contribution is licensed under the [MIT Licence](LICENSE).
