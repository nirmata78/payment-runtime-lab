"""Lesson 1: one payment, one table."""

from course import cards, cinema, key, lesson, note, part, picture, qs, says, setup, shell, slide, sql, table, yours

lesson(
    1, "One payment, one table", ["entity", "types", "money", "NOT NULL", "CHECK"],
    "From one sentence to a table that refuses bad data",
    ["N: Welcome. In seven short lessons, we design the database of a small payment service. We start with an empty page, "
     "and we finish with ten tables.",
     "N: Every lesson has the same four parts. Something happens in real life. We decide what to remember about it. "
     "We teach PostgreSQL to protect it. And then it's your turn.",
     "N: Today: one payment, and one table."])

# ── part 1 ──
part(1, "A customer buys a lamp", ["N: Part one. A customer buys a lamp."])

picture("Where we are going", "Ten tables by lesson 7. Today, one.", "map-1",
        ["N: This is the whole plan.",
         "[+]",
         "N: Ten tables, and the lines between them. Don't try to read it yet. By the end, you'll be able to explain every "
         "box and every line.",
         "[+]",
         "N: Today we build only the blue one: payment."])

slide("The use case", "One sale, and the questions that follow", cards(
    ("", "What happens", "A customer buys a lamp for $100 and pays by card. Our service takes the payment."),
    ("amb", "What someone will ask", "Was it paid? How much was it? When was that?"),
    ("red", "If we can't answer", "The shop ships a lamp nobody paid for. Or the customer pays twice."), cols=3),
    ["N: Here's the story.",
     "[+]",
     "N: A customer buys a lamp for one hundred dollars, and pays by card. Our service takes the payment for the shop.",
     "[+]",
     "N: That takes a few seconds. But the questions come later. Was it paid? How much was it? When was that?",
     "[+]",
     "N: If we can't answer, the shop ships a lamp nobody paid for. Or the customer pays again, because nobody knows.",
     "V: A database is there to answer tomorrow's questions about what happened today."])

slide("From the ground up", "Four words we use in every lesson", table(
    ["Word", "In a box of paper cards", "In PostgreSQL"],
    [["<b>Entity</b>", "The kind of thing we keep cards about: payments", "A table"],
     ["<b>Row</b>", "One card: one payment", "A row"],
     ["<b>Attribute</b>", "A line that every card has: the amount", "A column"],
     ["<b>Key</b>", "The number in the corner. No two cards share it.", "The primary key"]]),
    ["N: Four words first. Imagine a shop that keeps a box of paper cards, one card for each payment.",
     "[+]",
     "N: The entity is the kind of thing we keep cards about. Here, that's payments. In PostgreSQL, it becomes a table.",
     "[+]",
     "N: A row is one card. One payment.",
     "[+]",
     "N: An attribute is a line that every card has, like the amount. That's a column.",
     "[+]",
     "N: And the key is the number in the corner. No two cards share it. So when I say payment five, we both take out the "
     "same card."])

# ── part 2 ──
part(2, "What do we write on the card?", ["N: Part two. What do we write on the card?"])

slide("Choosing attributes", "Every column answers a question", table(
    ["Someone will ask", "So we keep"],
    [["Which payment do you mean?", "<code>payment_id</code>"],
     ["How much was it?", "<code>amount_minor</code> and <code>currency</code>"],
     ["Was it paid?", "<code>state</code>"],
     ["When did it start? When did it last change?", "<code>created_at</code> and <code>updated_at</code>"]]),
    ["N: How do we choose the attributes? Not by collecting everything that might be useful one day. For each column, we ask: "
     "which question does it answer?",
     "[+]",
     "N: Which payment do you mean? That's the key.",
     "[+]",
     "N: How much was it? That needs two columns. One hundred is not an amount of money. One hundred dollars is.",
     "[+]",
     "N: Was it paid? That's the state.",
     "[+]",
     "N: And when? When did it start, and when did it last change?",
     "V: No question, no column."])

slide("Choosing attributes", "What stays off the card", cards(
    ("red", "The card number", "Never. Storing it brings strict security rules and a real danger for customers. "
                               "The project forbids it."),
    ("amb", "The lamp", "The shop needs to know what was sold. We only move the money."),
    ("", "The shop", "It has facts of its own, so it gets its own table. That's lesson 2."), cols=3),
    ["N: Just as important is what we leave out.",
     "[+]",
     "N: The card number. Never. If you store it, you're responsible for keeping it safe, and strict rules apply to your whole "
     "system. The project's hard rules forbid it.",
     "[+]",
     "N: The lamp. The shop needs to know what was sold. We only move the money.",
     "[+]",
     "N: And the shop itself? We do need it. But a shop has facts of its own, so it gets its own table, in the next lesson."])

picture("The entity", "On paper first: a box and its attributes", "chen-payment",
        ["N: On paper, it looks like this.",
         "[+]",
         "N: The box is the entity. The ovals are its attributes, and the underlined one is the key. There are no types yet, and "
         "no SQL. That's the point. At this stage, you can still change your mind for free."])

slide("Types", "How do you store $100?", table(
    ["Type", "0.1 + 0.2", "For money?"],
    [["<code>float8</code>", "0.30000000000000004", "Never. It can't hold a tenth exactly."],
     ["<code>numeric</code>", "0.3", "Exact. But every program that reads it has to keep it exact."],
     ("pick", ["<code>bigint</code>, in cents", "10 + 20 = 30", "<b>Our choice.</b> $100 is stored as 10000."])], cls="bt sm mx"),
    ["N: Now the types. The first one matters most. How do you store one hundred dollars?",
     "[+]",
     "N: The first idea is a number with a decimal point, a float. Ask PostgreSQL for a tenth plus two tenths, and you get "
     "zero point three, with a four at the very end. A float can't hold a tenth exactly. For money, that's out.",
     "[+]",
     "N: Numeric is exact, and many systems work with it. Its weak spot is outside the database. One program reads it into a float, "
     "and the error is back.",
     "[+]",
     "N: So this project counts whole cents. One hundred dollars is stored as ten thousand. Whole numbers behave the same in "
     "Go, in Java and in PostgreSQL.",
     "V: Money is a whole number of the smallest unit, and it always has a currency.",
     "E: Why does the column say minor, and not cents? Because yen have no cents. Minor unit means the smallest unit a "
     "currency has."])

slide("Types", "What makes a good key?", table(
    ["Candidate", "What happens"],
    [("rej", ["Time and amount", "Two customers can pay $9.99 in the same second."]),
     ["1, 2, 3 … from the database", "Short and simple. But you only know it after the insert."],
     ["A random UUID", "Any program can make one. New rows land all over the index."],
     ("pick", ["<b>UUID version 7</b>", "Any program can make one, and it starts with the time. New rows land side by side."])],
    cls="bt sm mx"),
    ["N: Next, the key. What identifies a payment?",
     "[+]",
     "N: The time and the amount? No. Two customers can pay nine ninety-nine in the same second.",
     "[+]",
     "N: Numbers from the database, one, two, three? They're short and simple, and we'll use them for other tables. But you only "
     "know the number after the insert. Our service needs the ID before it writes anything.",
     "[+]",
     "N: A random UUID solves that. Any program can make one, without asking. But random means that new rows land all over "
     "the index, and that's extra work for the disk.",
     "[+]",
     "N: Version seven starts with the time. It's still unique, and new rows land side by side. PostgreSQL 18 can make them "
     "too, with a built-in function."])

slide("Types", "One word says where the payment is", table(
    ["State", "What it means"],
    [["<code>CREATED</code>", "We wrote it down. The card may be charged right now."],
     ["<code>UNKNOWN</code>", "The card <b>may</b> have been charged. We are finding out."],
     ["<code>CAPTURED</code>", "Charged."],
     ["<code>DECLINED</code>", "Not charged. Final."],
     ["<code>REFUNDED</code>", "All of it went back. Final."]]),
    ["N: And the state. It's one word out of a short list.",
     "[+]",
     "N: Created: we wrote it down, and the card may be charged right now.",
     "[+]",
     "N: Unknown: the card may have been charged, and we don't know yet. This one is special, and lesson three is about it.",
     "[+]",
     "N: Captured means charged.",
     "[+]",
     "N: Declined means it wasn't.",
     "[+]",
     "N: And refunded means that all of the money went back.",
     "N: We store the word itself, as text, and give PostgreSQL the list of words it may accept."])

picture("The table", "The same entity, ready for PostgreSQL", "erd-1",
        ["N: Now the same entity as a table. This is the kind of drawing we use from here on. Name on the left, type on the "
         "right.",
         "[+]",
         "N: The table is called payment.",
         "[+]",
         "N: The key is a UUID.",
         "[+]",
         "N: The amount is a bigint, a whole number up to nine quintillion. That's enough cents for everybody. The currency is "
         "text: three capital letters.",
         "[+]",
         "N: The state is text too.",
         "[+]",
         "N: And two times. The type is timestamp with time zone. It stores one exact moment, wherever you read it from."])

# ── part 3 ──
part(3, "Teach the table to say no", ["N: Part three. We teach the table to say no."])

cinema("The SQL in the videos is about a cinema", cards(
    ("", "In the videos", "A small cinema: films, halls, bookings. It shows how each tool of PostgreSQL works."),
    ("grn", "In your exercises", "The payment tables. The tools are the same, the rules are different. You write them.")),
    ["N: One thing before we start. If I showed you the payment table in SQL, you'd only copy it.",
     "[+]",
     "N: So the SQL in these videos is about something else: a small cinema, with films, halls and bookings.",
     "[+]",
     "N: The payment tables are yours. You'll need the same tools, but you decide which rule goes where."],
    kicker="How this works")

cinema("A table with rules", sql("""
CREATE TABLE film (
  film_id    uuid        PRIMARY KEY DEFAULT uuidv7(),
  title      text        NOT NULL,
  minutes    integer     NOT NULL CHECK (minutes > 0),
  rating     text        NOT NULL
             CHECK (rating IN ('ALL', '12', '16')),
  created_at timestamptz NOT NULL DEFAULT now()
);""", reveal=True),
    ["N: Here's the cinema's first table: the films.",
     "[+]",
     "N: Create table, and its name.",
     "[+]",
     "N: The key. Primary key means: always there, and never the same twice. If nobody gives an ID, the default makes one.",
     "[+]",
     "N: The title. Not null means that a film without a title is refused.",
     "[+]",
     "N: The length in minutes. The check says that it must be greater than zero.",
     "[+2]",
     "N: The age rating. Here, the check is a list: only these three words are allowed.",
     "[+]",
     "N: And the time of the insert, which PostgreSQL fills in by itself.",
     "[+]"])

cinema("Four guards, from left to right", table(
    ["Guard", "It refuses"],
    [["The type", "Text where a number belongs, or the 31st of February"],
     ["<code>NOT NULL</code>", "A row where the value is missing"],
     ["<code>CHECK</code>", "A value that breaks your rule"],
     ["<code>PRIMARY KEY</code>", "A row without a key, or with a key that is taken"]]),
    ["N: So four guards protect this table.",
     "[+]",
     "N: The type refuses text where a number belongs. It even refuses the thirty-first of February.",
     "[+]",
     "N: Not null refuses a missing value.",
     "[+]",
     "N: The check refuses a value that breaks your rule.",
     "[+]",
     "N: And the primary key refuses a second row with the same key.",
     "V: Every bug that the table refuses is a bug you'll never have to clean up."])

cinema("Now try to break it", sql("""
INSERT INTO film (title, minutes, rating)
VALUES ('Metropolis', -5, 'ALL');""") + says("""
ERROR:  new row for relation "film" violates check
        constraint "film_minutes_check\"""", "bad") + note(
    "The name of the rule is <b>table_column_check</b>. PostgreSQL made it, because we didn't."),
    ["N: Let's try to break it. A film that takes minus five minutes.",
     "[+]",
     "N: Refused. Read the end of the message: film minutes check. That's the name of the rule that said no. We didn't choose "
     "one, so PostgreSQL built it from the table and the column.",
     "N: You can choose the name yourself. It's worth it for the important rules, because that name is what you'll read in the "
     "log at three in the morning."])

setup("CREATE TABLE film_draft (title text, minutes integer CHECK (minutes > 0));")
qs("Pause and think", "A column has only <b>CHECK (minutes &gt; 0)</b>. Someone inserts a film without minutes. "
                      "Is it accepted?",
   ["I: A question for you. This column has only a check: minutes must be greater than zero. There's no not null. "
    "Somebody inserts a film without minutes. Is it accepted, or refused?",
    "[pause: 4.0]"])

cinema("NULL is not a wrong answer", sql("""
SELECT NULL > 0 AS answer;""") + says("""
 answer
--------

(1 row)""", "odd") + sql("""
INSERT INTO film_draft VALUES ('Metropolis', NULL);""", late=True) + says("""
INSERT 0 1""", "odd"),
    ["N: It's accepted. And that surprises almost everybody the first time.",
     "N: Null means: we don't know. So is an unknown number greater than zero?",
     "[+]",
     "N: PostgreSQL's answer is empty. It doesn't say yes, and it doesn't say no. It says unknown.",
     "[+]",
     "N: Now the insert. A check only refuses a clear no. This isn't a clear no.",
     "[+]",
     "N: So the row goes in, without its minutes.",
     "V: A check lets the unknown pass. So a check almost always travels together with not null."], cls="tight")

# ── part 4 ──
part(4, "The payment table is yours", ["N: Part four. The payment table is yours."])

yours("First on paper: what is wrong here?", sql("""
CREATE TABLE payment (
  id          integer,
  amount      float,
  card_number text,
  status      text,
  date        timestamp
);""", run=False) + note("Find at least six problems before you open the answer on the lesson page."),
    ["N: Every exercise has three small steps. The first one is always on paper.",
     "N: A colleague sends you this table. It works: PostgreSQL accepts it. But at least six things are wrong with it, or "
     "missing. Write them down before you open the answer on the lesson page."])

yours("Then in SQL: the payment table", table(
    ["Column", "The rule that your table enforces"],
    [["<code>amount_minor</code>", "From 1 to 999,999,999,999"],
     ["<code>currency</code>", "Exactly three capital letters"],
     ["<code>state</code>", "One of the five words. <code>CREATED</code> if nobody says otherwise."],
     ["<code>created_at</code>, <code>updated_at</code>", "The time of the insert, if nobody says otherwise"],
     ["all of them", "Never missing"]]),
    ["N: The second step: write the real table. The names and the types are in the drawing. The rules are here.",
     "[+]",
     "N: The amount is at least one, and it has an upper limit. That limit comes from the project's contract.",
     "[+]",
     "N: The currency is three capital letters. You'll need a pattern for that. The lesson page has a hint.",
     "[+]",
     "N: The state is one of the five words. What the service doesn't say, the table fills in: a new payment is created.",
     "[+]",
     "N: The same goes for both times.",
     "[+]",
     "N: And nothing may be missing.",
     "N: The third step is a small query: all payments that don't have a final answer yet."])

yours("How to check your work", shell("""
cd lessons/schema
./practice.sh start      # PostgreSQL 18, in Docker

# write sql/1_payment.sql and sql/q1_unfinished.sql

./practice.sh check 1    # runs your SQL, then the tests
./practice.sh psql       # look around by yourself
""") + note("In psql, <b>\\d payment</b> shows the table with all its rules."),
    ["N: To check your work, start PostgreSQL once. It runs in Docker, with the same version and the same roles as the "
     "project.",
     "N: Write your two files. Then run check, with the number of the lesson. It builds a fresh database from your SQL, and "
     "tries to break it. Every line says what was tested, and what PostgreSQL answered.",
     "N: And with P-S-Q-L you can look around by yourself. Backslash d, and the name of a table, shows all of its rules."])

key("Lesson 1 in three lines", [
    "A column answers a question. <b>No question, no column.</b>",
    "Money is a <b>whole number of the smallest unit</b>, with a currency.",
    "<code>CHECK</code> lets NULL pass, so it travels with <code>NOT NULL</code>."],
    ["N: Three things to take with you.",
     "[+]",
     "V: A column answers a question. No question, no column.",
     "[+]",
     "V: Money is a whole number of the smallest unit, with a currency.",
     "[+]",
     "V: A check lets null pass, so it travels with not null.",
     "N: Next time, we ask who gets the hundred dollars. It isn't only the shop. See you there."],
    heading="Take these with you")
