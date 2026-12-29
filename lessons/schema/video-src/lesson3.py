"""Lesson 3: payments, refunds, and the calls to the PSP."""

from course import cards, cinema, key, lesson, part, picture, qs, says, setup, slide, sql, table, yours

lesson(
    3, "What you asked for, and what you tried", ["attempt", "refund", "states", "partial index", "conditional UPDATE"],
    "Three tables for one question: was the card charged?",
    ["N: Welcome to lesson three. So far, we've been lucky. Every payment just worked.",
     "N: Today, the PSP doesn't answer. And that changes our tables."])

# ── part 1 ──
part(1, "The PSP does not answer", ["N: Part one. The PSP doesn't answer."])

picture("Where we are", "Today: attempts and refunds", "map-3",
        ["N: On the map, we're in the middle row.",
         "[+]",
         "N: The payment and the merchant are done.",
         "[+]",
         "N: Today we add the refund.",
         "[+]",
         "N: And the payment attempt. Look at how many lines meet there. It's the busiest table of the whole plan."])

picture("The use case", "Charged, or not?", "silent-psp",
        ["N: A customer buys the lamp again. This time, watch the messages.",
         "[+]",
         "N: The shop asks us for one hundred dollars.",
         "[+]",
         "N: We ask the PSP to charge the card.",
         "[+]",
         "N: The PSP charges the card.",
         "[+]",
         "N: And then the line goes dead. The answer never arrives.",
         "[+]",
         "N: We've waited one and a half seconds. The shop is waiting for us. What do we know? We know that we asked. We don't "
         "know what happened."])

qs("Pause and think", "The PSP is silent. What do you tell the shop: <b>it failed</b>, or <b>it worked</b>?",
   ["I: So, what do you tell the shop? That it failed? Or that it worked?",
    "[pause: 4.0]"])

slide("The use case", "Both answers can cost real money", table(
    ["We say", "If that is wrong"],
    [("rej", ["It failed", "The customer pays again, and is charged twice."]),
     ("rej", ["It worked", "The shop ships a lamp that nobody paid for."]),
     ("pick", ["<b>We don't know yet</b>", "Nothing breaks. The shop waits, and we find out."])], cls="bt sm mx"),
    ["N: It was a trick question.",
     "[+]",
     "N: If we say that it failed, the customer pays again. If the first charge did go through, that's two hundred dollars for "
     "one lamp.",
     "[+]",
     "N: If we say that it worked, the shop ships a lamp, and maybe nobody paid for it.",
     "[+]",
     "N: The only honest answer is: we don't know yet. The shop waits, and we ask the PSP again a little later.",
     "V: A timeout is not a no.",
     "N: And if we don't know is an answer, then our tables must be able to say it."])

# ── part 2 ──
part(2, "One wish, and the calls we make for it", ["N: Part two. One wish, and the calls we make for it."])

slide("Two entities, not one", "The order, and the phone calls", cards(
    ("", "The order", "One pizza. It is still one order if the line is busy and you call again."),
    ("", "The payment", "One lamp, $100. The customer wants to pay <b>once</b>."),
    ("amb", "The phone calls", "Each has its own time, its own number, and its own end."),
    ("amb", "The attempts", "Every call to a PSP. Each has its own reference, and its own end.")),
    ["N: Think of ordering a pizza by phone.",
     "[+]",
     "N: There's the order: one pizza. The line is busy, so you call again. It's still one order.",
     "[+]",
     "N: Our payment is the order. One lamp, and the customer wants to pay once.",
     "[+]",
     "N: And then there are the phone calls. Each one has its own time, and its own end. Busy. Cut off. Or: thirty minutes, "
     "please.",
     "[+]",
     "N: For us, that's the attempt. Every call to a PSP is one attempt, with its own reference and its own end.",
     "V: What you want is one entity. What you tried is another."])

slide("The attempt", "What do we write down about a call?", table(
    ["Question", "So we keep"],
    [["Which call was it?", "<code>attempt_ref</code>: we send it along, so the PSP knows it too"],
     ["What was it for?", "<code>payment_id</code>, and <code>kind</code>: <code>CHARGE</code> or <code>REFUND</code>"],
     ["Whom did we call?", "<code>processor</code>, and their own number: <code>processor_ref</code>"],
     ["How did it end?", "<code>state</code>"],
     ["When do we ask again?", "<code>next_inquire_at</code>"]]),
    ["N: What do we write down about a call?",
     "[+]",
     "N: Which call was it? We give it a reference of our own, and we send that reference to the PSP. Later we can ask: what "
     "happened to this one?",
     "[+]",
     "N: What was it for? The payment, and whether we wanted to charge or to refund.",
     "[+]",
     "N: Whom did we call? We have two PSPs. And the PSP has a number of its own for it.",
     "[+]",
     "N: How did it end? That's the state.",
     "[+]",
     "N: And if it didn't end: when do we ask again?"])

slide("The attempt", "Write it down before you call", cards(
    ("red", "Call first, write later", "The service dies during the call. There is no row. <b>Nobody knows</b> that a card may "
                                       "have been charged."),
    ("grn", "Write first, then call", "The service dies during the call. The row is there. We <b>ask the PSP</b> about "
                                      "its reference.")),
    ["N: And when do we write it down?",
     "[+]",
     "N: Imagine that we call first, and write later. The service dies in the middle of the call. Now there's no row, and "
     "nobody knows that a card may have been charged.",
     "[+]",
     "N: So we write first, and commit, and only then we call. If the service dies now, the row is still there. Somebody can "
     "pick it up and ask the PSP.",
     "V: First the note, then the call. This is hard rule four of the project."])

slide("The refund", "A refund is a wish, too", table(
    ["What the shop wants", "What we try"],
    [["<b>payment</b>: take $100 from the customer", "<b>payment_attempt</b>, kind <code>CHARGE</code>"],
     ["<b>refund</b>: give $20 back", "<b>payment_attempt</b>, kind <code>REFUND</code>"],
     ["<b>refund</b>: give another $30 back", "<b>payment_attempt</b>, kind <code>REFUND</code>"]]),
    ["N: Now the refund. The customer sends the lampshade back, and the shop returns twenty dollars.",
     "[+]",
     "N: We already have this pair: the payment is the wish, and the attempt is the call.",
     "[+]",
     "N: A refund is a wish, too. The shop wants to give twenty dollars back. The call to the PSP is another attempt, of the "
     "kind refund.",
     "[+]",
     "N: And there can be more than one refund for one payment. So the refund gets its own table: one payment, many refunds."])

slide("States", "Three tables, three lists of words", table(
    ["Table", "Not finished", "Finished"],
    [["<code>payment</code>", "CREATED, UNKNOWN", "CAPTURED, DECLINED, REFUNDED"],
     ["<code>refund</code>", "CREATED, UNKNOWN", "SUCCEEDED, DECLINED"],
     ["<code>payment_attempt</code>", "ATTEMPTING, UNKNOWN", "SUCCEEDED, DECLINED, NOT_SENT"]]),
    ["N: Each of the three has a state, and each has its own words.",
     "[+]",
     "N: The payment, you know from lesson one.",
     "[+]",
     "N: The refund is similar, but it succeeds instead of being captured.",
     "[+]",
     "N: And the attempt has two words of its own. Attempting means: the call may be running right now. Not sent means: we "
     "know for sure that the PSP never got it.",
     "E: Every table has the word unknown. That's lesson three in one word."])

picture("States", "The life of a payment", "state-payment",
        ["N: Here's the life of a payment.",
         "[+]",
         "N: It starts as created.",
         "[+]",
         "N: The PSP says yes: captured.",
         "[+]",
         "N: The PSP says no: declined.",
         "[+]",
         "N: Silence: unknown.",
         "[+]",
         "N: Then we ask again, until we know. It did go through: captured.",
         "[+]",
         "N: Or it never arrived there: declined.",
         "[+]",
         "N: And when all the money went back, it's refunded.",
         "N: Now look for the arrows that aren't there. Nothing leads from declined to captured. So when we move a payment, we "
         "always have to check where it comes from."])

picture("The tables", "Two new tables, and three new columns", "erd-3",
        ["N: And as tables.",
         "[+]",
         "N: The attempt points to its payment. The refund ID has a question mark: only a refund has one, a charge doesn't. "
         "You know that pattern.",
         "[+]",
         "N: The refund points to its payment, and its attempt points back to it.",
         "[+]",
         "N: The payment gets three new columns. How much of it is refunded. And a version, which goes up with every change. So "
         "when two pieces of news arrive in the wrong order, the shop can tell which one is newer.",
         "[+]",
         "N: And the reason, if it was declined. Only then."])

# ── part 3 ──
part(3, "Only one may win", ["N: Part three. Only one may win. Back to the cinema."])

setup("""CREATE TABLE screening (
  screening_id bigint PRIMARY KEY,
  seats_total integer NOT NULL,
  seats_sold integer NOT NULL DEFAULT 0,
  CONSTRAINT not_oversold CHECK (seats_sold BETWEEN 0 AND seats_total)
);
INSERT INTO screening VALUES (7, 100, 99);
CREATE TABLE booking (
  booking_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  screening_id bigint NOT NULL REFERENCES screening,
  seat_no integer NOT NULL,
  state text NOT NULL DEFAULT 'HELD' CHECK (state IN ('HELD', 'PAID', 'CANCELLED'))
);""")
cinema("Can a seat be booked twice?", table(
    ["What happens", "The row in <code>booking</code>"],
    [["Ann books seat 12", "seat 12, <code>HELD</code>"],
     ["Bob wants seat 12", "Must be <b>refused</b>"],
     ["Ann cancels", "seat 12, <code>CANCELLED</code>"],
     ["Bob tries again", "Must be <b>accepted</b>: seat 12, <code>HELD</code>"]]),
    ["N: Can a seat be booked twice?",
     "[+]",
     "N: Ann books seat twelve.",
     "[+]",
     "N: Bob wants the same seat. That must be refused.",
     "[+]",
     "N: Then Ann cancels. Her row stays in the table, because we want to know what happened.",
     "[+]",
     "N: Now Bob tries again, and this time it must work.",
     "N: So a normal unique key is too strict. Ann's cancelled booking would block the seat forever. The rule is only about "
     "bookings that are alive."])

cinema("Unique, but only among the living", sql("""
CREATE UNIQUE INDEX one_live_booking
ON booking (screening_id, seat_no)
WHERE state IN ('HELD', 'PAID');""") + sql("""
INSERT INTO booking (screening_id, seat_no)
VALUES (7, 12);
INSERT INTO booking (screening_id, seat_no)
VALUES (7, 12);""", late=True) + says("""
INSERT 0 1
ERROR:  duplicate key value violates unique constraint
        "one_live_booking"
DETAIL:  Key (screening_id, seat_no)=(7, 12) already
        exists.""", "bad"),
    ["N: PostgreSQL has a tool for exactly this: a partial unique index. It has a where. Only rows that are held or paid are in "
     "the index at all. A cancelled booking isn't, so it can't be in the way.",
     "[+]",
     "N: Seat twelve, twice.",
     "[+]",
     "N: The first one is in. The second one is refused. And it doesn't matter how many clerks try at the same moment. The index "
     "lets one of them through.",
     "V: If only one may win, let a unique index decide."], cls="tight")

setup("""UPDATE booking SET state = 'CANCELLED';
INSERT INTO booking (screening_id, seat_no) VALUES (7, 12);""")
picture("Side example: a cinema", "Two clerks and the last seat", "two-clerks",
        ["N: Now a race that no index can decide. One seat is left, any seat. And two clerks want to sell it.",
         "[+]",
         "N: Clerk A asks: is a seat free?",
         "[+]",
         "N: Yes, one.",
         "[+]",
         "N: In the same moment, clerk B asks.",
         "[+]",
         "N: Yes, one.",
         "[+]",
         "N: A sells it.",
         "[+]",
         "N: B sells it, too.",
         "[+]",
         "N: One seat, and two tickets. Both clerks did everything right. Only the answer was already old when they used it.",
         "V: First read, then write: in between, the world can change."])

cinema("Ask and write in one statement", sql("""
UPDATE screening SET seats_sold = seats_sold + 1
WHERE screening_id = 7 AND seats_sold < seats_total;""") + says("""
UPDATE 1""") + sql("""
UPDATE screening SET seats_sold = seats_sold + 1
WHERE screening_id = 7 AND seats_sold < seats_total;""", late=True) + says("""
UPDATE 0""", "odd"),
    ["N: The way out: one statement that asks and writes. The question moves into the where.",
     "[+]",
     "N: The first clerk gets update one. One row was changed. The seat is sold.",
     "[+]",
     "N: The second clerk runs the same statement. If both come in the same moment, PostgreSQL lets the second one wait, and "
     "then it looks at the row again.",
     "[+]",
     "N: Update zero. No row was changed, because no seat was free. That's not an error. It's the answer: no.",
     "V: Always look at how many rows an update changed."], cls="tight")

cinema("And if somebody forgets the question?", sql("""
UPDATE screening SET seats_sold = seats_sold + 1
WHERE screening_id = 7;""") + says("""
ERROR:  new row for relation "screening" violates check
        constraint "not_oversold\"""", "bad"),
    ["N: And if somebody forgets to ask? One day, somebody will.",
     "[+]",
     "N: Then a check on the table catches it: the seats we've sold can't be more than the seats we have.",
     "N: So there are two guards. The where gives a polite answer. The check is the last line of defence.",
     "E: The project does the same with refunds. They can never add up to more than the payment."])

cinema("Move only from the right place", sql("""
UPDATE booking SET state = 'PAID'
WHERE screening_id = 7 AND seat_no = 12
  AND state = 'HELD';
""") + says("""
UPDATE 1""") + sql("""
UPDATE booking SET state = 'PAID'
WHERE screening_id = 7 AND seat_no = 12
  AND state = 'HELD';
""", late=True) + says("""
UPDATE 0""", "odd"),
    ["N: The same idea works for states. A booking may become paid, but only if it's held.",
     "[+]",
     "N: One row. It's paid now.",
     "[+]",
     "N: And if a second message arrives and says the same thing again?",
     "[+]",
     "N: Zero rows. Somebody was faster, and there's nothing left to do. No double booking, and no error."], cls="tight")

# ── part 4 ──
part(4, "Attempts and refunds", ["N: Part four. It's your turn."])

yours("First on paper: which rows are there?", table(
    ["Day", "What happens"],
    [["Monday", "The customer pays $100 for the lamp. The PSP says yes."],
     ["Tuesday", "The customer sends the lampshade back. The shop returns $20."],
     ["Tuesday", "For the refund, the PSP is silent."]]) + '<div class="note"><br>Write down every row of '
    '<code>payment</code>, <code>refund</code> and <code>payment_attempt</code>, with its state.</div>',
    ["N: First on paper, a short story.",
     "[+]",
     "N: On Monday, the customer pays one hundred dollars for the lamp, and the PSP says yes.",
     "[+]",
     "N: On Tuesday, the lampshade comes back, and the shop returns twenty dollars.",
     "[+]",
     "N: And for that refund, the PSP is silent.",
     "N: Now write down all the rows in the three tables, and the state of each one. How much of the payment is refunded? "
     "Compare it with the lesson page."])

yours("Then in SQL", table(
    ["What", "The rules"],
    [["<code>payment_attempt</code>", "Starts as <code>ATTEMPTING</code>. A refund on refund calls, and only there."],
     ["<code>refund</code>", "Its own amount, its own state, a reason only if declined"],
     ["<code>payment</code>", "Three new columns. Refunds never go above the amount."],
     ["One live charge", "A second charge is refused while the first one is running, unknown or done."]]),
    ["N: Then in SQL. It's the biggest file of the course, but you know every piece.",
     "[+]",
     "N: The attempt. A refund call names its refund, and a charge doesn't.",
     "[+]",
     "N: The refund, with its own amount and its own state. A reason, but only if it was declined.",
     "[+]",
     "N: Three new columns for the payment. And refunds never go above the amount.",
     "[+]",
     "N: And the most important line of the whole project. One payment has at most one live charge. Think of seat twelve: which "
     "attempts are alive?"])

yours("And one statement: the PSP says yes", cards(
    ("", "What it does", "Moves one payment to <code>CAPTURED</code>, and raises its version by one"),
    ("amb", "What it must survive", "It runs <b>twice</b> for the same payment. Or the payment was declined in the meantime.")),
    ["N: Last, one statement. The PSP says that it charged the card.",
     "[+]",
     "N: Move the payment to captured, and raise its version.",
     "[+]",
     "N: The check runs it twice for the same payment. And once for a payment that was declined in the meantime. Update zero is "
     "a good answer there."])

key("Lesson 3 in three lines", [
    "A timeout is <b>not a no</b>. Write down what you tried, <b>before</b> you try it.",
    "Unique only among the living: a <b>partial index</b>.",
    "Ask and write in <b>one statement</b>. <code>UPDATE 0</code> is an answer."],
    ["N: Three things to take with you.",
     "[+]",
     "V: A timeout is not a no. Write down what you tried, before you try it.",
     "[+]",
     "V: If only the living rows must be unique, you need a partial index.",
     "[+]",
     "V: Ask and write in one statement. Update zero is an answer.",
     "N: Next time, the shop asks a simple question: how much money do you owe me? See you in lesson four."],
    heading="Take these with you")
