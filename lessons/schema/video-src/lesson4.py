"""Lesson 4: the journal. Every movement of money, written down twice."""

from course import cards, cinema, key, lesson, note, part, picture, proof, qs, says, setup, slide, sql, table, yours

lesson(
    4, "Where is the money?", ["double entry", "journal", "SUM", "GROUP BY", "rounding"],
    "A ledger: every movement of money, written down twice",
    ["N: Welcome to lesson four. Today it's about the heart of the project: the ledger.",
     "N: It's an old idea. Shopkeepers used it five hundred years ago, on paper. And it needs only two tables."])

# ── part 1 ──
part(1, "How much do you owe me?", ["N: Part one. How much do you owe me?"])

picture("Where we are", "Today: the journal", "map-4",
        ["N: On the map, we go to the top right corner.",
         "[+]",
         "N: Five tables are done.",
         "[+]",
         "N: Today, we add the journal entries.",
         "[+]",
         "N: And the journal transactions. Those two always come together."])

slide("The use case", "The shop calls, and asks two questions", table(
    ["Question", "What a good answer looks like"],
    [["How much do you owe me?", "One number: <b>$77.00</b>"],
     ["Why?", "The story behind it: <b>+ $97.00</b> for the lamp, <b>− $20.00</b> for the lampshade"]]),
    ["N: Remember the lamp? It was paid on Monday, and on Tuesday the shop gave twenty dollars back. Now the shop calls.",
     "[+]",
     "N: How much do you owe me? That's one number. Seventy-seven dollars.",
     "[+]",
     "N: And then the second question, the one that's harder: why? Ninety-seven for the lamp, minus twenty for the lampshade.",
     "E: Every bank gets these two questions, every day."])

qs("Pause and think", "Our <code>account</code> table has no column for the <b>balance</b>. Why not just add one?",
   ["I: Our account table has no column for the balance. We could add one, and change it with every payment. Why don't we? Try to "
    "find two reasons.",
    "[pause: 4.0]"])

slide("The use case", "A balance forgets", table(
    ["Idea", "What happens"],
    [("rej", ["A column <code>balance</code>", "97 becomes 77. The old number is gone, and nobody can say <b>why</b>."]),
     ("rej", ["The same column, and a busy shop", "Every payment wants to change the same row. They stand in a <b>queue</b>."]),
     ("pick", ["Write down every <b>movement</b>", "The balance is their sum. And the list is the story."])],
    cls="bt sm mx"),
    ["N: Here are two.",
     "[+]",
     "N: First: a balance forgets. Ninety-seven becomes seventy-seven, and the old number is gone. If it's wrong one day, nobody "
     "can say why.",
     "[+]",
     "N: Second: a busy shop. A thousand customers pay, and every payment wants to change the same row. They'd all stand in a "
     "queue.",
     "[+]",
     "N: So we don't write down how much there is. We write down what moved. If you want the balance, you add it up.",
     "V: Store the movements. The balance is their sum."])

# ── part 2 ──
part(2, "Written down twice", ["N: Part two. Written down twice."])

cinema("Popcorn does not disappear", table(
    ["Where", "Boxes"],
    [["cellar", "<b>−3</b>"],
     ["counter", "<b>+3</b>"],
     ["together", "<b>0</b>"]]) + note("Nothing was made, and nothing was lost. It only moved."),
    ["N: Before we talk about money: popcorn. Our cinema keeps it in the cellar. On Friday, somebody takes three boxes to the "
     "counter. What do we write down?",
     "[+]",
     "N: Three boxes less in the cellar.",
     "[+]",
     "N: Three boxes more at the counter.",
     "[+]",
     "N: Together, that's zero. And it has to be zero. If we only wrote down one of the two, a box could get lost, and the books "
     "wouldn't notice.",
     "V: This is called double entry. Every movement is written down twice, and the sum is zero."], kicker="The idea")

picture("The idea", "The same with money", "postings",
        ["N: Now the lamp.",
         "[+]",
         "N: You know these three accounts from lesson two.",
         "[+]",
         "N: The customer paid. The PSP has one hundred dollars for us. Plus ten thousand cents.",
         "[+]",
         "N: Most of it belongs to the shop. Minus nine thousand seven hundred.",
         "[+]",
         "N: And three dollars belong to us. Now the row adds up to zero.",
         "[+]",
         "N: The refund goes the other way. The PSP has twenty dollars less for us, and we owe the shop twenty dollars less. "
         "Zero again. We keep our fee, that's a rule of the project.",
         "[+]",
         "N: And the balances are the sums of the columns. We owe the shop seventy-seven dollars. There's our answer."])

slide("The idea", "How to read plus and minus", cards(
    ("grn", "Plus: where the money is", "The PSP has $100 for us: <b>+10000</b>"),
    ("", "Minus: whose money it is", "The shop's part: <b>−9700</b><br>Our part: <b>−300</b>")),
    ["N: The minus is confusing at first. We earned three dollars, and it says minus three hundred?",
     "[+]",
     "N: Read it like this. Plus says where the money is. It's at the PSP.",
     "[+]",
     "N: Minus says whose money it is. Ninety-seven dollars belong to the shop, and three belong to us.",
     "N: Both sides talk about the same hundred dollars. That's why the sum is zero.",
     "E: Accountants say debit and credit. For us, plus and minus are enough."])

slide("The entities", "An envelope, with slips of paper in it", cards(
    ("", "The envelope", "<code>journal_txn</code><br>What happened, when, and which <b>attempt</b> it belongs to"),
    ("amb", "The slips", "<code>journal_entry</code><br>One account, and one signed amount. <b>Two or three</b> in every "
                         "envelope")),
    ["N: How many entities are there? Think of an envelope with slips of paper in it.",
     "[+]",
     "N: The envelope says what happened: a capture, or a refund. And which attempt it belongs to. In the project, that's the "
     "journal transaction.",
     "[+]",
     "N: The slips are the journal entries. Each one names an account and an amount. In a capture, there are usually three of "
     "them. In a refund, two."])

slide("The entities", "One attempt, one envelope", table(
    ["Who comes and says: the charge went through", "What happens"],
    [["The PSP, in its answer", "The first one puts an envelope into the journal"],
     ["The PSP, when we ask again later", "The attempt has its envelope already: <b>refused</b>"],
     ["The PSP's file, at night", "The attempt has its envelope already: <b>refused</b>"]]),
    ["N: Every envelope belongs to one attempt. And every attempt gets one envelope, at most. Why is that so important?",
     "[+]",
     "N: Because the same news can reach us in three ways. In the answer of the PSP.",
     "[+]",
     "N: When we ask again later.",
     "[+]",
     "N: And in the file that the PSP sends us at night.",
     "N: Without this rule, one lamp could be in our books three times. With it, the first one wins, and the others are refused. "
     "You already know the tool: unique."])

slide("The entities", "Nobody uses an eraser", table(
    ["Oops: a posting was wrong", "What do we do?"],
    [("rej", ["Change the entry", "The books of yesterday say something else today."]),
     ("rej", ["Delete it", "The money was never there? Nobody will believe us."]),
     ("pick", ["Add a <b>new envelope</b> that puts it right", "The mistake stays, and the repair is next to it."])],
    cls="bt sm mx"),
    ["N: One more rule from the paper days. Nobody uses an eraser. So what if a posting was wrong?",
     "[+]",
     "N: Change it? Then yesterday's books say something else today.",
     "[+]",
     "N: Delete it? Then the story has a hole.",
     "[+]",
     "N: We add a new envelope that puts it right. The mistake stays in the books, and so does the repair.",
     "V: The journal only grows."])

slide("The entities", "Where do the odd cents go?", table(
    ["Amount", "3 % of it", "Our fee", "For the shop"],
    [["$100.00", "300 cents", "300", "9700"],
     ["$9.99", "29.97 cents", "<b>29</b>", "970"],
     ["$0.33", "0.99 cents", "<b>0</b>: no entry at all", "33"]]),
    ["N: And the last detail: cents can't be split.",
     "[+]",
     "N: Three percent of one hundred dollars, that's easy.",
     "[+]",
     "N: Three percent of nine ninety-nine is almost thirty cents, but not quite. The project rounds the fee down. The shop gets "
     "the rest. So calculate only the fee, and subtract it. If you round both parts, a cent can disappear.",
     "[+]",
     "N: And a sale of thirty-three cents has a fee of zero. An entry of zero says nothing, so we don't write it. Then this "
     "envelope has only two slips."])

picture("The tables", "Two new tables", "erd-4",
        ["N: And here they are.",
         "[+]",
         "N: The journal transaction, our envelope. It points to its attempt. Zero or one means: an attempt has an envelope, or it "
         "has none yet.",
         "[+]",
         "N: And the journal entry. It points to its envelope and to its account. The amount is called signed minor: a whole "
         "number of cents, with a sign.",
         "N: Seven tables. You have the core of a payment system now."])

# ── part 3 ──
part(3, "Ask the journal", ["N: Part three. How to ask the journal. We're back in the cellar with the popcorn."])

cinema("Envelopes and slips, for popcorn", sql("""
CREATE TABLE stock_move (
  move_id bigint GENERATED ALWAYS AS IDENTITY
          PRIMARY KEY,
  reason  text   NOT NULL
);
CREATE TABLE stock_leg (
  leg_id  bigint GENERATED ALWAYS AS IDENTITY
          PRIMARY KEY,
  move_id bigint  NOT NULL REFERENCES stock_move,
  shelf   text    NOT NULL,
  boxes   integer NOT NULL CHECK (boxes <> 0)
);"""),
    ["N: The move is the envelope, and it has a reason.",
     "N: The legs are the slips: one shelf, and a number of boxes. Plus if they arrive, minus if they leave. And never zero."],
    cls="tight")

setup("""WITH m AS (INSERT INTO stock_move (reason) VALUES ('delivery') RETURNING move_id)
INSERT INTO stock_leg (move_id, shelf, boxes) SELECT move_id, shelf, boxes FROM m, (VALUES ('supplier', -20), ('cellar', 20)) AS l (shelf, boxes);""")
cinema("Write both in one statement", sql("""
WITH m AS (
  INSERT INTO stock_move (reason) VALUES ('friday')
  RETURNING move_id
)
INSERT INTO stock_leg (move_id, shelf, boxes)
SELECT m.move_id, l.shelf, l.boxes
FROM m, (VALUES ('cellar', -3), ('counter', 3))
        AS l (shelf, boxes);""") + says("""
INSERT 0 2"""),
    ["N: How do you write an envelope and its slips? The slips need the number of the envelope, and that number doesn't exist "
     "yet.",
     "N: You can do it in one statement. The first part writes the envelope, and returning hands its new number over. The second "
     "part writes the slips with it.",
     "[+]",
     "N: Two rows: the two slips.",
     "N: Two statements are fine as well, as long as they're in one transaction. Never leave an envelope behind that's empty."],
    cls="tight")

setup("""WITH m AS (INSERT INTO stock_move (reason) VALUES ('saturday') RETURNING move_id)
INSERT INTO stock_leg (move_id, shelf, boxes) SELECT move_id, shelf, boxes FROM m, (VALUES ('cellar', -5), ('counter', 4), ('kiosk', 1)) AS l (shelf, boxes);""")
cinema("How much is where?", sql("""
SELECT shelf, sum(boxes) AS boxes
FROM stock_leg
GROUP BY shelf
ORDER BY shelf;""") + says("""
  shelf   | boxes
----------+-------
 cellar   |    12
 counter  |     7
 kiosk    |     1
 supplier |   -20"""),
    ["N: Now the first question of the shop: how much is there?",
     "N: Group by shelf puts all slips of one shelf on one pile. And sum adds up every pile.",
     "[+]",
     "N: Twelve boxes in the cellar, seven at the counter, one at the kiosk. And the supplier has a minus: that's where they all "
     "came from.",
     "N: Add up the four numbers. What do you get? Zero, of course."], cls="tight")

cinema("And how did we get there?", sql("""
SELECT leg_id, boxes,
       sum(boxes) OVER (ORDER BY leg_id) AS then_there
FROM stock_leg
WHERE shelf = 'cellar'
ORDER BY leg_id;""") + says("""
 leg_id | boxes | then_there
--------+-------+------------
      2 |    20 |         20
      3 |    -3 |         17
      5 |    -5 |         12"""),
    ["N: The second question: why?",
     "N: A sum with over doesn't put the rows on a pile. It keeps every row, and adds up as it goes. That's called a running "
     "total.",
     "[+]",
     "N: Twenty boxes came. Three went away, seventeen left. Five more, twelve left. That's the story behind the twelve.",
     "E: Your bank statement looks exactly like this."], cls="tight")

setup("""WITH m AS (INSERT INTO stock_move (reason) VALUES ('sunday') RETURNING move_id)
INSERT INTO stock_leg (move_id, shelf, boxes) SELECT move_id, 'cellar', -1 FROM m;""")
cinema("Which envelope is wrong?", sql("""
SELECT move_id, sum(boxes)
FROM stock_leg
GROUP BY move_id
HAVING sum(boxes) <> 0;""") + says("""
 move_id | sum
---------+-----
       4 |  -1""", "bad"),
    ["N: And now the question that only double entry can answer. Did somebody make a mistake?",
     "N: This time, we make one pile for each envelope. Where looks at rows, before they're on a pile. Having looks at the piles. "
     "It keeps only those that don't add up to zero.",
     "[+]",
     "N: Envelope number four. On Sunday, one box left the cellar, and it arrived nowhere. Somebody was hungry.",
     "V: Every wrong envelope gives itself away."], cls="tight")

cinema("Small traps with numbers", table(
    ["You write", "You get", "So"],
    [["<code>999 * 300 / 10000</code>", "29", "Rounded down. That's what we want."],
     ["<code>999 * (300 / 10000)</code>", "<b>0</b>", "First multiply, then divide."],
     ["<code>sum(…)</code> of no rows", "<b>NULL</b>, not 0", "<code>coalesce(sum(…), 0)</code>"],
     ["<code>sum(…)</code> of a <code>bigint</code>", "a <code>numeric</code>", "<code>sum(…)::bigint</code>"]]),
    ["N: Before it's your turn, a few small traps with numbers.",
     "[+]",
     "N: If you divide a whole number by a whole number, PostgreSQL cuts off the rest. For our fee, that's exactly right.",
     "[+]",
     "N: But divide first, and you get zero. Three hundred divided by ten thousand is zero, and the rest is gone. So multiply "
     "first.",
     "[+]",
     "N: The sum of nothing isn't zero, it's null. An account without entries needs coalesce. It takes the first value that isn't "
     "null.",
     "[+]",
     "N: And the sum of big integers is a numeric, because it could be too big. We want whole cents, so we turn it back."])
proof("""SELECT 999 * 300 / 10000 AS a, 999 * (300 / 10000) AS b, sum(boxes) IS NULL AS c, coalesce(sum(boxes), 0) AS d,
  pg_typeof(sum(boxes::bigint)) AS e, pg_typeof(sum(boxes::bigint)::bigint) AS f FROM stock_leg WHERE shelf = 'lobby';""", """
 a  | b | c | d |    e    |   f
----+---+---+---+---------+--------
 29 | 0 | t | 0 | numeric | bigint""")

# ── part 4 ──
part(4, "Two tables, and the shop's answer", ["N: Part four. It's your turn."])

yours("First on paper: write the slips", table(
    ["What happens", "The slips"],
    [["A payment of $50.00. The fee is 3 %.", "?"],
     ["A refund of $20.00 from it", "?"],
     ["A payment of $0.33. The fee is 3 %.", "?"]]),
    ["N: First on paper. Three envelopes. Which slips are in each of them?",
     "[+]",
     "N: A payment of fifty dollars.",
     "[+]",
     "N: Twenty dollars of it go back.",
     "[+]",
     "N: And a payment of thirty-three cents.",
     "N: For each slip, write the account and the amount with its sign. Then add up every envelope. You know what must come out."])

yours("Then in SQL", table(
    ["File", "What it does"],
    [["<code>4_ledger.sql</code>", "The two tables. One envelope for each attempt, and no entry of 0"],
     ["<code>q4_balances.sql</code>", "The balance of every account of one merchant. No entries? Then 0."],
     ["<code>q4_post_capture.sql</code>", "Optional: write the whole envelope of a capture in one statement"]]),
    ["N: Then in SQL.",
     "[+]",
     "N: The two tables. They're small, and you know every rule that they need.",
     "[+]",
     "N: Then the answer for the shop: all balances of one merchant. Accounts without entries are on the list, too, with a zero. "
     "Left join, coalesce, and the right type.",
     "[+]",
     "N: And if you want more: one statement that takes an attempt, and writes the whole envelope. With the fee, the right PSP, "
     "and no slip with a zero. It's the hardest query of the course, so it's optional."])

key("Lesson 4 in three lines", [
    "Store the <b>movements</b>. The balance is their sum.",
    "Every envelope adds up to <b>zero</b>. Plus is where the money is, minus is whose it is.",
    "Round <b>once</b>, and subtract. Multiply first, then divide."],
    ["N: Three things to take with you.",
     "[+]",
     "V: Store the movements. The balance is their sum.",
     "[+]",
     "V: Every envelope adds up to zero.",
     "[+]",
     "V: Round once, and subtract the rest.",
     "N: One problem is left. On Sunday, a wrong envelope got into the books, and nobody stopped it. Next time, PostgreSQL will. "
     "See you in lesson five."],
    heading="Take these with you")
