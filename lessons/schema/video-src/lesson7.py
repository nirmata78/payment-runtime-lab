"""Lesson 7: the books of the other side, and the finished ERD."""

from course import cards, cinema, key, lesson, part, picture, proof, qs, says, setup, slide, sql, table, yours

lesson(
    7, "The other side's books", ["reconciliation", "FULL JOIN", "IS DISTINCT FROM", "index", "the final ERD"],
    "One last table, and then the whole picture",
    ["N: Welcome to the last lesson. Nine tables are done, and one is left.",
     "N: And at the end, we look at the whole picture. Ten tables, and you know why each of them is there."])

# ── part 1 ──
part(1, "The PSP sends its list", ["N: Part one. The PSP sends its list."])

picture("Where we are", "Today: the differences", "map-7",
        ["N: Look how blue the map is.",
         "[+]",
         "N: Nine tables, and you've built them all.",
         "[+]",
         "N: The last one is the reconciliation break. Reconciliation means: we compare our books with the books of the PSP. A "
         "break is a difference."])

slide("The use case", "Every night, two lists", table(
    ["Attempt", "Our books", "The PSP's file"],
    [["101", "$50.00", "$50.00"],
     ["102", "$20.00", ""],
     ["103", "", "$20.00"],
     ["together", "<b>$70.00</b>", "<b>$70.00</b>"]]),
    ["N: Every night, the PSP sends us a file with every charge and every refund that it knows. We have a list, too. So let's "
     "compare.",
     "[+]",
     "N: Attempt one hundred and one is on both lists.",
     "[+]",
     "N: Then we have a charge of twenty dollars.",
     "[+]",
     "N: And the PSP has a charge of twenty dollars.",
     "[+]",
     "N: And together? Seventy dollars, on both sides."])

qs("Pause and think", "The totals are the same. <b>Is everything fine?</b>",
   ["I: The totals are the same, to the cent. Is everything fine?",
    "[pause: 4.0]"])

slide("The use case", "Two mistakes can hide each other", cards(
    ("red", "102: only in our books", "We think that a customer paid. The PSP has <b>never heard of it</b>. This money will "
                                      "never come."),
    ("red", "103: only in the file", "A card was charged. <b>Our books know nothing</b> about it. A customer is waiting for a "
                                     "lamp.")),
    ["N: Nothing is fine. Look at the references. They're two different charges.",
     "[+]",
     "N: Number one hundred and two is only in our books. We'd pay the shop, but the money never comes.",
     "[+]",
     "N: Number one hundred and three is only in the file. A real person paid, and we don't know it.",
     "V: Never compare the totals. Compare line by line."])

# ── part 2 ──
part(2, "A difference is a task", ["N: Part two. A difference is a task."])

slide("Breaks", "Four kinds of difference", table(
    ["Type", "What it means"],
    [["<code>MISSING_AT_PSP</code>", "We have it, and the file doesn't."],
     ["<code>MISSING_IN_LEDGER</code>", "The file has it, and we don't."],
     ["<code>AMOUNT_DIFF</code>", "Both have it, but the amount or the currency is different."],
     ["<code>DUPLICATE_AT_PSP</code>", "The file has it twice."]]),
    ["N: What can be different? There are four kinds.",
     "[+]",
     "N: Missing at the PSP: we have it, and the file doesn't.",
     "[+]",
     "N: Missing in the ledger: the other way round.",
     "[+]",
     "N: Both have it, but with another amount. Or with the same number in another currency.",
     "[+]",
     "N: And a duplicate: the file has it twice. Maybe somebody paid twice for one lamp."])

slide("Breaks", "What do we write down?", table(
    ["Question", "So we keep"],
    [["Which file was it?", "<code>processor</code>, <code>settlement_date</code>"],
     ["What is different?", "<code>attempt_ref</code>, <code>break_type</code>, and <b>both amounts</b>"],
     ["Who takes care of it?", "<code>owner</code>"],
     ["Until when?", "<code>sla_due_at</code>"],
     ["Is it solved?", "<code>status</code>: <code>OPEN</code> or <code>RESOLVED</code>"]]),
    ["N: For every difference, we write a row. What's in it?",
     "[+]",
     "N: Which file it was: the PSP, and the day.",
     "[+]",
     "N: What's different: the attempt, the kind, and both amounts. One of them may be missing.",
     "[+]",
     "N: And now it gets interesting. Who takes care of it?",
     "[+]",
     "N: Until when?",
     "[+]",
     "N: And is it solved?",
     "V: A difference that belongs to nobody stays forever."])

slide("Breaks", "One line that is not a foreign key", cards(
    ("red", "With a foreign key", "The PSP reports a reference that we have <b>never seen</b>. The insert is refused. We lose "
                                  "exactly the break that matters most."),
    ("grn", "Without one", "We can write it down. The line in the diagram is <b>dashed</b>: usually it exists, but not always.")),
    ["N: One thing is unusual here. The break has an attempt reference, but it isn't a foreign key. Why not?",
     "[+]",
     "N: A foreign key says: this attempt must exist. But maybe the PSP reports one that we've never seen. Then the insert is "
     "refused, and we lose exactly the news that matters most.",
     "[+]",
     "N: So this time, we leave the rule out, on purpose.",
     "V: Every rule needs a reason. And if you leave one out, that needs a reason, too."])

picture("The tables", "The last table", "erd-7",
        ["N: And here it is.",
         "[+]",
         "N: The break. Look at the four columns with UK. Together, they're unique: the PSP, the day, the attempt, and the type. "
         "So if the comparison runs twice, the second run finds the same differences, but it can't write them again. You know "
         "how: on conflict, do nothing.",
         "N: And that was table number ten."])

# ── part 3 ──
part(3, "Two lists, side by side", ["N: Part three. Two lists, side by side. One last time, we go to the cinema."])

setup("""CREATE TABLE our_list (film text PRIMARY KEY, hall integer NOT NULL, tickets integer NOT NULL);
INSERT INTO our_list VALUES ('Metropolis', 1, 120), ('Nosferatu', 1, 80), ('Faust', 1, 45);
CREATE TABLE their_list (film text NOT NULL, tickets integer NOT NULL);
INSERT INTO their_list VALUES ('Metropolis', 120), ('Nosferatu', 75), ('Sunrise', 45);""")
cinema("Keep both sides", sql("""
SELECT film, o.tickets AS ours, t.tickets AS theirs
FROM our_list o
FULL JOIN their_list t USING (film)
ORDER BY film;""") + says("""
    film    | ours | theirs
------------+------+--------
 Faust      |   45 |
 Metropolis |  120 |    120
 Nosferatu  |   80 |     75
 Sunrise    |      |     45"""),
    ["N: A website sells tickets for us, and it sends us its list. We have our own list. So which join do we take?",
     "N: A normal join keeps only what's on both lists. A left join keeps our side. But we need both sides. That's a full join.",
     "[+]",
     "N: Metropolis is fine. Nosferatu has two different numbers. Faust is only on our list, and Sunrise is only on theirs."],
    cls="tight")

cinema("Find what is different", table(
    ["The condition", "What it finds"],
    [["<code>WHERE o.tickets &lt;&gt; t.tickets</code>", "Nosferatu. <b>Two are missing!</b>"],
     ["<code>WHERE o.tickets IS DISTINCT FROM t.tickets</code>", "Faust, Nosferatu, Sunrise"]]),
    ["N: Now we only want the differences.",
     "[+]",
     "N: Not equal? That finds Nosferatu. But Faust and Sunrise are missing. Why? One side is null. Is forty-five different from "
     "unknown? PostgreSQL says: I don't know. And where only keeps a clear yes.",
     "[+]",
     "N: Is distinct from takes null as a value like any other. Now all three are there.",
     "E: That's null again, for the last time. I promise."])
proof("""SELECT film FROM our_list o FULL JOIN their_list t USING (film) WHERE o.tickets <> t.tickets ORDER BY film;""", """
   film
-----------
 Nosferatu
(1 row)""")
proof("""SELECT film FROM our_list o FULL JOIN their_list t USING (film) WHERE o.tickets IS DISTINCT FROM t.tickets ORDER BY film;""", """
   film
-----------
 Faust
 Nosferatu
 Sunrise
(3 rows)""")

cinema("Give every difference a name", sql("""
SELECT film,
  CASE WHEN t.film IS NULL THEN 'only on our list'
       WHEN o.film IS NULL THEN 'only on theirs'
       ELSE 'another number' END AS finding
FROM our_list o
FULL JOIN their_list t USING (film)
WHERE o.tickets IS DISTINCT FROM t.tickets
ORDER BY film;""") + says("""
   film    |     finding
-----------+------------------
 Faust     | only on our list
 Nosferatu | another number
 Sunrise   | only on theirs"""),
    ["N: And then we give every difference a name. Case goes through its lines from top to bottom, and takes the first one that "
     "fits.",
     "N: Their film is null? Then it's only on our list. Our film is null? Then it's only on theirs. And everything that's left is "
     "on both lists, with another number.",
     "[+]",
     "N: Three findings, and each one has a name."], cls="tight")

setup("""INSERT INTO our_list VALUES ('Variety', 2, 60);
INSERT INTO their_list VALUES ('Metropolis', 120);""")
cinema("Two traps before the join", table(
    ["The trap", "What to do"],
    [["Metropolis is <b>twice</b> on their list. The join returns it twice.", "Fold their list first: one row for each film, "
      "with a <code>count(*)</code>."],
     ["This website sells only hall 1. <code>WHERE o.hall = 1</code> after the join also <b>drops Sunrise</b>.",
      "Choose our rows first, then join."]]),
    ["N: Two traps are left, and both of them wait before the join.",
     "[+]",
     "N: First: a film is twice on their list. Then the join returns it twice as well. So fold their list first. One row for each "
     "film, with a count. If the count is two, you've found a duplicate.",
     "[+]",
     "N: Second: this website only sells tickets for hall one. If you say so after the join, you lose Sunrise. On that row, our "
     "side is empty, so our hall is null, and null isn't one. So choose your rows first, in a small query of their own, and then "
     "join."])
proof("SELECT film, count(*) FROM our_list JOIN their_list USING (film) WHERE film = 'Metropolis' GROUP BY film;", "Metropolis | 2")
proof("""SELECT string_agg(DISTINCT film, ' ' ORDER BY film) AS after_the_join FROM our_list o FULL JOIN their_list t USING (film)
WHERE o.hall = 1 AND o.tickets IS DISTINCT FROM t.tickets;""", """
 after_the_join
-----------------
 Faust Nosferatu""")
proof("""SELECT string_agg(DISTINCT film, ' ' ORDER BY film) AS before_the_join FROM (SELECT * FROM our_list WHERE hall = 1) o
FULL JOIN their_list t USING (film) WHERE o.tickets IS DISTINCT FROM t.tickets;""", """
     before_the_join
-------------------------
 Faust Nosferatu Sunrise""")

setup("""SET max_parallel_workers_per_gather = 0;
CREATE TABLE booking AS SELECT n AS booking_id, n / 4 AS screening_id, n % 200 AS seat_no FROM generate_series(1, 200000) n;
ALTER TABLE booking ADD PRIMARY KEY (booking_id);
ANALYZE booking;""")
cinema("How does PostgreSQL find a row?", sql("""
EXPLAIN (COSTS OFF)
SELECT * FROM booking WHERE screening_id = 77;""") + says("""
 Seq Scan on booking
   Filter: (screening_id = 77)""", "odd") + sql("""
CREATE INDEX by_screening ON booking (screening_id);
EXPLAIN (COSTS OFF)
SELECT * FROM booking WHERE screening_id = 77;""", late=True) + says("""
 Index Scan using by_screening on booking
   Index Cond: (screening_id = 77)"""),
    ["N: And one last tool. Explain doesn't run a query. It tells you how PostgreSQL would do it.",
     "[+]",
     "N: Seq scan: it reads the whole table, from the first row to the last, to find four bookings. Because nobody told it where "
     "to look.",
     "[+]",
     "N: An index is like the index of a book. It's sorted, and it points to the right page.",
     "[+]",
     "N: Now it goes straight there.",
     "N: PostgreSQL makes an index for every primary key, and for every unique rule. But not for a foreign key. If you often look "
     "for the many side, you have to make it yourself."], cls="tight")

# ── part 4 ──
part(4, "The whole picture", ["N: Part four. The whole picture."])

picture("The whole picture", "Ten tables, one sale", "map-all",
        ["N: Here's the map from lesson one, one last time. Let's walk through it with a customer and a lamp.",
         "[+]",
         "N: There's a shop, with its accounts.",
         "[+]",
         "N: A customer wants to pay: that's a payment.",
         "[+]",
         "N: We call the PSP: an attempt. And if money goes back: a refund, with an attempt of its own.",
         "[+]",
         "N: The money moves in the books: an envelope, and its entries.",
         "[+]",
         "N: The shop asks twice: the idempotency key.",
         "[+]",
         "N: We tell the shop what happened: an outbox event.",
         "[+]",
         "N: And at night, we compare: a break, if there is one."])

picture("The final ERD", "The sale: five tables", "erd-final-a",
        ["N: And now with every column. This is the final ERD of the project, in two halves. The first half is the sale.",
         "[+]",
         "N: The merchant, with its fee and its webhook.",
         "[+]",
         "N: The accounts: labels, without a balance.",
         "[+]",
         "N: The payment: what the customer wants.",
         "[+]",
         "N: The refund: what goes back.",
         "[+]",
         "N: And the attempts: what we really tried."])

picture("The final ERD", "The books, the messages, and the checks", "erd-final-b",
        ["N: The second half is everything around it.",
         "[+]",
         "N: The journal transaction. One for each attempt, at most.",
         "[+]",
         "N: Its entries, which always add up to zero.",
         "[+]",
         "N: The key, with the answer that we gave.",
         "[+]",
         "N: The event that has to go out.",
         "[+]",
         "N: And the break that somebody has to solve. That's all ten."])

yours("Your last exercise", table(
    ["What", "How"],
    [["On paper", "Draw the ten boxes and their lines <b>without looking</b>. Then compare."],
     ["<code>7_recon.sql</code>", "The table <code>recon_break</code>, with its rules, and the rights of the service"],
     ["<code>q7_compare.sql</code>", "Our attempts at <code>psp-a</code> against its file: only the differences"]]),
    ["N: Your last exercise has three parts.",
     "[+]",
     "N: First, take a white sheet of paper, and draw the ten boxes and their lines. Without looking. If a line is missing, that's "
     "the lesson to watch again.",
     "[+]",
     "N: Then the last table.",
     "[+]",
     "N: And then the big query: our attempts against the file. Full join, is distinct from, case, and the two traps before the "
     "join. You have all the pieces."])

yours("Some choices are yours", table(
    ["The project's docs leave open", "This course chose"],
    [["How do we find the key of a request that died?", "<code>idempotency_key.attempt_ref</code>"],
     ["Which type has the stored answer?", "<code>text</code>, so that it stays the same"],
     ["What are the states of a break called?", "<code>OPEN</code> and <code>RESOLVED</code>"]]),
    ["N: One honest word about this ERD. The project's documents say what the tables have to do. But they don't name every "
     "column. So this course had to choose a few things.",
     "[+]",
     "N: The key remembers its attempt, so that we can finish a request that died in the middle.",
     "[+]",
     "N: The answer is stored as text.",
     "[+]",
     "N: And a break is open, or resolved.",
     "N: The lesson page has the whole list. When you build the real thing, choose again. If you find something better, take it."],
    kicker="Before you build it")

yours("From here to issue 6", table(
    ["You have", "The issue wants"],
    [["Seven SQL files", "Migrations for Flyway, in the same order"],
     ["Merchant 42 and its accounts", "Seed data for merchants, accounts and fees"],
     ["Seven checks", "Tests in Java, with the same names"],
     ["Ten tables", "jOOQ reads them, and writes Java classes for them"]]),
    ["N: And then, it's time for the real issue. You have almost everything already.",
     "[+]",
     "N: Seven files that build the database step by step. That's what a migration is.",
     "[+]",
     "N: Test data.",
     "[+]",
     "N: Checks that try to break your rules. The issue wants the same as tests in Java. Three of the names, you've seen in the "
     "output already.",
     "[+]",
     "N: And ten tables. A tool called jOOQ reads them, and generates the Java classes."], kicker="What comes next")

key("The course in three lines", [
    "Start with the <b>use case</b>. Every question becomes a column, every answer a rule.",
    "Let the <b>database</b> say no. It never sleeps, and it never forgets.",
    "Write down what you <b>tried</b>, what <b>moved</b>, and what has to be <b>sent</b>."],
    ["N: Three things to take with you, this time from the whole course.",
     "[+]",
     "V: Start with the use case. Every question becomes a column, and every answer becomes a rule.",
     "[+]",
     "V: Let the database say no. It never sleeps, and it never forgets.",
     "[+]",
     "V: Write down what you tried, what moved, and what has to be sent.",
     "N: That's it. You started with one table and six columns. Now you have the database of a payment system. It can lose its "
     "connection, and it still doesn't lose a cent. Well done."],
    heading="Take these with you")
