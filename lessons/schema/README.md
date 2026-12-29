# The database in seven lessons

Seven short videos with exercises. You start with one table for one payment, and you finish with the ten tables of
[issue #6](https://github.com/nirmata78/payment-runtime-lab/issues/6), designed and written by yourself.

The videos show the use case, the drawing and the tools. Their SQL is about something else: a small cinema. The SQL of the
payment tables is yours to write, so you won't find it anywhere in this folder.

| Lesson | You build | You learn | Video |
|---|---|---|---|
| [1 · One payment, one table](lesson-1.md) | `payment` | Entities, types, money, `NOT NULL`, `CHECK` | 12 min |
| [2 · Who gets the money](lesson-2.md) | `merchant`, `account` | Relationships, foreign keys, test data, `UNIQUE` and NULL | 12 min |
| [3 · What you asked for, and what you tried](lesson-3.md) | `refund`, `payment_attempt` | States, partial unique index, conditional `UPDATE` | 11 min |
| [4 · Where is the money?](lesson-4.md) | `journal_txn`, `journal_entry` | Double entry, `SUM`, `GROUP BY`, rounding | 11 min |
| [5 · Rules that hold at the commit](lesson-5.md) | The rules and the rights | Deferred triggers, append-only tables, `GRANT` | 10 min |
| [6 · Asked twice, charged once](lesson-6.md) | `idempotency_key`, `outbox_event` | `ON CONFLICT`, `SKIP LOCKED`, partial index | 12 min |
| [7 · The other side's books](lesson-7.md) | `recon_break`, and the whole ERD | `FULL JOIN`, `IS DISTINCT FROM`, `EXPLAIN` | 10 min |

## Start

You need Docker. Work on a branch of your own, and don't merge it: git tracks the files in `sql/`, and the next person
should find them empty.

```bash
git switch -c schema-practice
cd lessons/schema
./practice.sh start      # PostgreSQL 18 with the project's databases and roles
```

Every lesson then has the same steps:

1. **Watch** `videos/lesson-1.mp4`. The videos are not in the repo: [make them](#the-videos) once.
2. **On paper:** open the page of the lesson and do the first step with a pencil. The answer is folded.
3. **In SQL:** write the tables in `sql/1_payment.sql` and the query in `sql/q1_unfinished.sql`. The files are there, and
   empty except for a comment.
4. **Check:** `./practice.sh check 1`

The lessons build on each other. `check 3` takes an empty database, runs your files 1, 2 and 3, and then tries to break
lesson 3.

| Command | What it does |
|---|---|
| `./practice.sh check 3` | Checks one lesson |
| `./practice.sh check all` | Checks them all, until one fails |
| `./practice.sh psql` | Opens the database as the owner of the tables. `\dt` lists the tables, `\d payment` shows one with all its rules, and `\q` leaves. |
| `./practice.sh psql app` | The same, but with the rights of the service |
| `./practice.sh stop` | Deletes the practice database. Your SQL files stay. |

**`check` empties the practice database first.** Tables that you made by hand in psql are gone after it, so keep your work
in `sql/`. The practice database is a copy of its own, and never touches the one of `make up`. It listens on port 5434;
`PRACTICE_PORT` changes that.

## When a check fails

```text
FAIL  refuses an amount of 0
  ran   INSERT INTO payment (payment_id, amount_minor, currency) VALUES ('…', 0, 'USD')
  want  a CHECK that refuses it
  got   accepted
```

`ran` is the statement, `want` is what should have happened, and `got` is what PostgreSQL did. Copy the statement into
psql and play with it. The columns are checked first, and if one of them is wrong, the check stops there. If PostgreSQL
refused something, `got` starts with its error code:

| Code | Who said no |
|---|---|
| `23502` | `NOT NULL` |
| `23503` | A foreign key |
| `23505` | A primary key, or something else that is unique |
| `23514` | A `CHECK` |
| `42501` | A right that is missing |
| `42P01`, `42703` | There is no such table, or no such column. Mostly a typo. |
| `55P03` | It had to wait for a lock, and gave up |
| `P0001` | A trigger, with `RAISE EXCEPTION` |

**"The checks can fill your tables with test data" fails?** Then you have a rule that the page doesn't ask for. It may
even be a good one. Look at the statement, and decide if you want to keep it.

**Stuck?** Open the hints of the page one by one. They ask a question, or show the tool with the cinema. If that isn't
enough, ask Claude for the next hint, and paste what the check said. When all checks pass, ask for a review. There is more
than one good way to write these tables.

## How to read the drawings

| In the drawing | It means |
|---|---|
| `PK` | Primary key. If a table has two of them, both columns together are the key. |
| `FK` | Foreign key: the value has to exist in the other table. |
| `UK` | Unique. In `account` and in `recon_break`, the marked columns are unique together. |
| `text?` | The value may be missing. Without the `?`, it's `NOT NULL`. |
| `1`, `N`, `0..1` | One, many, at most one |
| Yellow | New in this lesson |
| A grey table | You have built it before. Often, only the columns that matter here are shown. |
| A dashed line | Usually the other row exists, but PostgreSQL doesn't check it. |

## The videos

They are too big for the repo, so git ignores `videos/`. They are made here, from the scripts in `video-src/`:

```bash
cd lessons/schema/video-src
python3 build.py 1       # one lesson. Without a number: all seven
```

This needs the slide kit of [design-room](https://github.com/nirmata78/design-room): its `reference-solution` skill, with
its Python environments, and `ffmpeg`. Put a checkout next to this repo, or set `REFERENCE_SOLUTION_KIT` to the kit's
folder. Each video comes with captions, as `.srt` and `.vtt`. The voices are synthetic.

| Command | What it does |
|---|---|
| `python3 build.py --draft 1` | Checks the layout, and writes a picture of every slide to `build/lesson-1/shots` |
| `python3 build.py --sql 1` | Runs the SQL of the slides in the practice PostgreSQL, in a database of its own, and compares the answers with the slides |
| `python3 build.py --pages` | Draws the diagrams of these pages again |
