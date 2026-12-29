"""Lesson 6: a request that comes twice, and a message that must not get lost."""

from course import cards, cinema, key, lesson, note, part, picture, proof, qs, says, setup, slide, sql, table, yours

lesson(
    6, "Asked twice, charged once", ["idempotency key", "ON CONFLICT", "outbox", "SKIP LOCKED"],
    "A request that comes twice, and a message that must not get lost",
    ["N: Welcome to lesson six. In lesson three, the PSP didn't answer us. Today, it's our own answer that gets lost.",
     "N: Networks lose things. It's nobody's fault, and it happens every day. A good database makes it harmless."])

# ── part 1 ──
part(1, "The shop asks again", ["N: Part one. The shop asks again."])

picture("Where we are", "Today: keys and events", "map-6",
        ["N: On the map, we go to the bottom row.",
         "[+]",
         "N: Seven tables are done, and the journal is safe.",
         "[+]",
         "N: Today we add the outbox event, for the news that we send.",
         "[+]",
         "N: And the idempotency key, for the requests that we get. It's a long word for a simple idea."])

picture("The use case", "One lamp, paid twice", "lost-answer",
        ["N: Here's what can happen.",
         "[+]",
         "N: The shop asks for one hundred dollars.",
         "[+]",
         "N: We ask the PSP.",
         "[+]",
         "N: It worked. The card is charged.",
         "[+]",
         "N: And now our answer gets lost on the way to the shop. The shop waits, and hears nothing.",
         "[+]",
         "N: So it asks again. That's the right thing to do! It doesn't know that it worked.",
         "[+]",
         "N: And we charge the card again. Two hundred dollars, for one lamp. And nobody made a mistake."])

qs("Pause and think", "The second request looks <b>exactly</b> like the first one. How do you know that it isn't a <b>second lamp</b>?",
   ["I: The second request looks exactly like the first. Maybe the customer really wants two lamps. How can you tell?",
    "[pause: 4.0]"])

slide("The use case", "One lamp twice, or two lamps?", table(
    ["Idea", "What happens"],
    [("rej", ["Same shop, same amount, same minute", "Two customers can buy the same lamp. Both are real."]),
     ("rej", ["Look at our <code>payment_id</code>", "The shop doesn't know it. That's the answer that got lost."]),
     ("pick", ["The shop makes a <b>key</b>, and sends it along", "Same key: the same wish. New key: a new wish."])],
    cls="bt sm mx"),
    ["N: Let's go through the ideas.",
     "[+]",
     "N: Same shop, same amount, same minute? Two customers can buy the same lamp in the same minute. We'd lose a real sale.",
     "[+]",
     "N: Look at our payment ID? The shop never got it. It was in the answer that got lost.",
     "[+]",
     "N: So the shop has to help. Before it asks for the first time, it makes a key, just a random word. If it asks again, it "
     "sends the same key again.",
     "V: Only the one who asks can know if it's the same wish. So the one who asks makes the key."])

# ── part 2 ──
part(2, "A key, and a mailbox", ["N: Part two. A key, and a mailbox."])

slide("The idempotency key", "What do we remember about a key?", table(
    ["We keep", "Because"],
    [["<code>merchant_id</code>, <code>idem_key</code>", "Two shops may choose the same word."],
     ["<code>request_hash</code>", "Same key, but another amount? Then something is wrong."],
     ["<code>state</code>", "Is the first request still running?"],
     ["<code>response_status</code>, <code>response_body</code>", "The answer. We may have to say it again."],
     ["<code>expires_at</code>", "After 7 days, we may forget it."]]),
    ["N: What do we have to remember?",
     "[+]",
     "N: The key itself, together with the merchant. Two shops may choose the same word, and they don't know about each other.",
     "[+]",
     "N: A fingerprint of the request. That's a hash: a short number that changes if anything in the request changes.",
     "[+]",
     "N: The state: is the first request still running, or is it done?",
     "[+]",
     "N: The answer, as we gave it.",
     "[+]",
     "N: And the day when we may forget all of it. After a week."])

slide("The idempotency key", "The key is there already. What now?", table(
    ["The first request", "We answer"],
    [["is finished", "The stored answer, <b>word for word</b>. Nothing is charged."],
     ["is still running", "<code>409</code>: wait a second, then ask again."],
     ["was a different one", "<code>422</code>: this key is taken."]]),
    ["N: So a request comes in, and its key is there already. What do we say?",
     "[+]",
     "N: The first request is finished: we say the same thing again, word for word. The card isn't touched.",
     "[+]",
     "N: It's still running: please wait a second.",
     "[+]",
     "N: The fingerprint is different: somebody used an old key for a new request. That's a bug in the shop, and we say so.",
     "E: That's all the word idempotent means. You can ask twice, and it happens once."])

slide("The outbox", "The other direction: we call the shop", table(
    ["Idea", "What happens"],
    [("rej", ["Call the shop, then commit", "The commit fails. The shop ships a lamp that nobody paid for."]),
     ("rej", ["Commit, then call the shop", "The service dies in between. The shop never hears about it."]),
     ("pick", ["Write the message <b>into the same commit</b>", "Both are saved, or none. Somebody sends it later."])],
    cls="bt sm mx"),
    ["N: Now the other direction. The payment is captured, and we want to tell the shop. When do we call?",
     "[+]",
     "N: Before the commit? Then the commit fails, and the shop has heard something that isn't true.",
     "[+]",
     "N: After the commit? Then the service dies right in between. The payment is saved, but the shop never hears about it.",
     "[+]",
     "N: The trick: we don't call. We write the message into a table, in the same commit as the payment. Either both are there, or "
     "none. And another program sends it, a moment later.",
     "V: Don't send it now. Write down that it has to be sent. That's an outbox."])

slide("The outbox", "What do we write down about a message?", table(
    ["We keep", "Because"],
    [["<code>event_id</code>", "The shop can see: I had this one already."],
     ["<code>event_type</code>, <code>payload</code>", "What happened"],
     ["<code>status</code>", "<code>PENDING</code>, <code>DELIVERED</code>, or <code>PARKED</code>: we gave up"],
     ["<code>attempts</code>", "How often did we try?"],
     ["<code>next_attempt_at</code>", "When do we try again?"]]),
    ["N: And what do we write down?",
     "[+]",
     "N: An ID. We may have to send a message twice, and then the shop can say: I had this one already.",
     "[+]",
     "N: What happened, and to which payment.",
     "[+]",
     "N: The status. It's waiting, or it was delivered. Or it's parked: we tried many times, and now a person has to look at it.",
     "[+]",
     "N: How often we tried.",
     "[+]",
     "N: And when we try again."])

picture("The tables", "Two new tables", "erd-6",
        ["N: And as tables.",
         "[+]",
         "N: The idempotency key. Its primary key has two columns: the merchant, and the word that the shop chose. The question "
         "marks tell you what's missing while the request is still running.",
         "N: The attempt helps us to finish the job if our service dies in the middle. An attempt belongs to one request, so "
         "it's unique.",
         "[+]",
         "N: And the outbox event. It knows its payment and its merchant.",
         "N: That's nine tables. Only one is left."])

# ── part 3 ──
part(3, "Only once, and nobody waits", ["N: Part three. Only once, and nobody waits. Back to the cinema."])

setup("""CREATE TABLE coat_check (hall_id bigint NOT NULL, tag text NOT NULL, coat text NOT NULL, PRIMARY KEY (hall_id, tag));""")
cinema("One tag, one coat", sql("""
INSERT INTO coat_check (hall_id, tag, coat)
VALUES (1, 'A7', 'red scarf')
ON CONFLICT DO NOTHING;""") + says("""
INSERT 0 1""") + sql("""
INSERT INTO coat_check (hall_id, tag, coat)
VALUES (1, 'A7', 'blue coat')
ON CONFLICT DO NOTHING;""", late=True) + says("""
INSERT 0 0""", "odd"),
    ["N: In the cinema, you leave your coat at the door, and you get a tag with a number. Hall and tag are the primary key.",
     "[+]",
     "N: Tag A seven, a red scarf. One row was inserted. The tag is mine.",
     "[+]",
     "N: Somebody else wants to use the same tag. On conflict, do nothing.",
     "[+]",
     "N: Zero rows. No error, and nothing changed. It just says: somebody was here before you.",
     "V: One row means that it's yours. Zero rows mean that somebody was faster."], cls="tight")

slide("The technique", "Why not look first?", cards(
    ("red", "SELECT, then INSERT", "Two requests look at the same moment. Both see <b>nothing</b>, and both go on. One of them "
                                   "crashes, or the card is charged twice."),
    ("grn", "INSERT first", "One of them gets the row. The other one <b>waits for its commit</b>, and then gets 0 rows.")),
    ["N: Why don't we look first, and insert only if the key isn't there?",
     "[+]",
     "N: Remember the two clerks and the last seat. Two requests look at the same moment, and both see nothing. Then both go on. "
     "At best, one of them runs into an error. At worst, both charge the card.",
     "[+]",
     "N: If you insert first, PostgreSQL decides. One gets the row. The other has to wait until the first one commits, and then it "
     "gets zero.",
     "V: Insert first. This is hard rule three of the project."])

cinema("Word for word", sql("""
SELECT '{"b": 1,   "a": 2}'::jsonb AS as_jsonb,
       '{"b": 1,   "a": 2}'::text  AS as_text;""") + says("""
     as_jsonb     |      as_text
------------------+--------------------
 {"a": 2, "b": 1} | {"b": 1,   "a": 2}""", "odd"),
    ["N: We want to give the same answer again, word for word. So which type should the answer have? It's JSON, so why "
     "don't we use the JSON type?",
     "[+]",
     "N: Because it tidies up. It sorts the fields, and removes the spaces. The content is the same, but the letters aren't. "
     "Text gives you back exactly what you put in.",
     "E: For the payload of an event, the JSON type is fine. We send it once, and nobody compares it letter by letter."])

picture("Side example: a cinema", "Two printers, one list", "pollers",
        ["N: Now the outbox. In the cinema, two printers print the tickets, and they share one list.",
         "[+]",
         "N: These jobs are waiting.",
         "[+]",
         "N: Printer A takes the first two, and locks them.",
         "[+]",
         "N: A moment later, printer B looks at the list. The first two are locked. Normally, B would wait for A. But we tell it "
         "to skip whatever is locked.",
         "[+]",
         "N: So B takes the next two. Nobody waits, and no ticket is printed twice."])

setup("""CREATE TABLE print_job (job_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, what text NOT NULL,
  status text NOT NULL DEFAULT 'PENDING', next_try_at timestamptz NOT NULL DEFAULT now());
INSERT INTO print_job (what, next_try_at) SELECT 'ticket ' || n, now() - interval '1 minute' + n * interval '1 second' FROM generate_series(1, 5) n;""")
cinema("Take what nobody else has", sql("""
SELECT job_id FROM print_job
WHERE status = 'PENDING' AND next_try_at <= now()
ORDER BY next_try_at LIMIT 2
FOR UPDATE SKIP LOCKED;""") + says("""
 job_id
--------
      1
      2"""),
    ["N: In SQL, it starts with a select. We want jobs that are pending and due. The oldest first, and two at most.",
     "N: The last line is the new one. For update puts a lock on these rows, until the commit. And skip locked says: if somebody "
     "else has a lock, don't wait. Take the next one.",
     "[+]",
     "N: Jobs one and two."], cls="tight")

cinema("Choose and move, in one statement", sql("""
WITH due AS (
  SELECT job_id FROM print_job
  WHERE status = 'PENDING' AND next_try_at <= now()
  ORDER BY next_try_at LIMIT 2
  FOR UPDATE SKIP LOCKED
)
UPDATE print_job j
SET next_try_at = now() + interval '30 seconds'
FROM due WHERE j.job_id = due.job_id
RETURNING j.job_id;""", gives="job_id 1 2") + note("It returns 1 and 2. The next printer gets 3 and 4."),
    ["N: But a lock only lasts until the commit. Then the jobs would be free again, and due, and printer B would take them, too.",
     "N: So we do one more thing in the same statement. The jobs that we chose are moved thirty seconds ahead. Now they aren't due "
     "any more, and nobody else will take them. We commit, and then we print in peace.",
     "N: Returning gives us their numbers: one and two. The next printer gets three and four."], cls="tight")
proof("""WITH due AS (SELECT job_id FROM print_job WHERE status = 'PENDING' AND next_try_at <= now() ORDER BY next_try_at LIMIT 2 FOR UPDATE SKIP LOCKED)
UPDATE print_job j SET next_try_at = now() + interval '30 seconds' FROM due WHERE j.job_id = due.job_id RETURNING j.job_id;""", "job_id 3 4")

slide("The technique", "Why 30 seconds ahead?", table(
    ["The printer", "What happens to the job"],
    [["prints, and marks the job as done", "Finished."],
     ["breaks before it prints", "Due again after 30 seconds. Another printer takes it."],
     ["prints, and breaks <b>before it marks it</b>", "Due again. It is printed <b>twice</b>."]]),
    ["N: Why do we move them ahead?",
     "[+]",
     "N: Usually, the printer prints, and marks the job as done.",
     "[+]",
     "N: But if it breaks, nobody has to clean up. After thirty seconds, the job is due again, and the other printer takes it.",
     "[+]",
     "N: One case is left. It prints, and breaks before it can say so. Then the ticket is printed twice. You can't avoid that. "
     "You can only choose: maybe never, or maybe twice.",
     "V: We choose: at least once. That's why every event has an ID."])

picture("The technique", "Don't remember the last number", "late-commit",
        ["N: One trap. Can't we just remember the last event that we sent, and look for higher numbers?",
         "[+]",
         "N: Transaction A writes event seven. It isn't committed yet, so nobody can see it.",
         "[+]",
         "N: Transaction B writes event eight, and commits.",
         "[+]",
         "N: We look: there's an eight. We send it, and remember eight.",
         "[+]",
         "N: Now A commits, and event seven appears.",
         "[+]",
         "N: We look for numbers above eight. Nothing.",
         "[+]",
         "N: Event seven is never sent. Numbers are handed out in order, but commits aren't. So we ask for the status, never for "
         "the last number."])

cinema("An index for the few that wait", sql("""
CREATE INDEX print_job_due ON print_job (next_try_at)
WHERE status = 'PENDING';""") + note(
    "Millions of jobs are done. A handful is waiting. The index holds <b>only the handful</b>."),
    ["N: And the last piece. The list gets longer every day. After a year, there are millions of jobs, and almost all of them are "
     "done. But the printers ask again and again: what's next?",
     "N: You know partial indexes from lesson three. This one isn't unique, it's only for speed. It holds nothing but the jobs that "
     "are still waiting. So it stays small, however long the list gets."])

# ── part 4 ──
part(4, "Keys and events", ["N: Part four. It's your turn."])

yours("First on paper: what do you answer?", table(
    ["", "The shop sends", "Your answer"],
    [["1", "Key <b>K-9</b>, a lamp for $100", "?"],
     ["2", "K-9 again, while the first one is still running", "?"],
     ["3", "K-9 again, after it was finished", "?"],
     ["4", "K-9, a lamp for <b>$200</b>", "?"],
     ["5", "<b>K-10</b>, a lamp for $100", "?"]]),
    ["N: First on paper. Five requests, one after the other. What do you answer? And how often is the card charged?",
     "[+]",
     "N: Key K nine, a lamp for one hundred dollars.",
     "[+]",
     "N: The same again, while the first one is still running.",
     "[+]",
     "N: The same again, a minute later.",
     "[+]",
     "N: K nine, but for two hundred dollars.",
     "[+]",
     "N: And K ten, for one hundred dollars."])

yours("Then in SQL: 6_keys_events.sql", table(
    ["What", "The rules"],
    [["<code>idempotency_key</code>", "Finished <b>with</b> an answer, running <b>without</b> one. A hash of 32 bytes. Expires after 7 "
                                      "days."],
     ["<code>outbox_event</code>", "Starts as <code>PENDING</code>, never tried, and due at once"],
     ["The rights", "Keys: also delete, because we can release one. Events: no delete."],
     ["An index", "Only for the events that still have to go out"]]),
    ["N: Then in SQL. Two tables, and now you give the rights as well.",
     "[+]",
     "N: The key. If it's completed, it has a status and a body. If it's in progress, it has neither.",
     "[+]",
     "N: The event. A new one is pending, and due at once.",
     "[+]",
     "N: The rights. The service may delete a key. If we're sure that the PSP never got anything, we give the key back, and the "
     "shop can try again. But it never deletes an event.",
     "[+]",
     "N: And an index for the events that are waiting."])

yours("And one statement: claim the next events", cards(
    ("", "What it does", "Takes up to <b>50</b> events that are due, moves them <b>30 seconds</b> ahead, and returns their IDs"),
    ("amb", "What it must survive", "Two pollers run it <b>at the same moment</b>. Neither waits, and no event goes to both.")),
    ["N: And one statement: claim the next events.",
     "[+]",
     "N: Up to fifty that are due. Move them thirty seconds ahead, and return their IDs.",
     "[+]",
     "N: The check starts two of them at the same moment. If one has to wait for the other, you'll see it."])

key("Lesson 6 in three lines", [
    "The one who asks <b>makes the key</b>. We insert it first.",
    "Don't send. <b>Write down</b> that it has to be sent, in the same commit.",
    "<code>SKIP LOCKED</code>: many workers, one list, and nobody waits."],
    ["N: Three things to take with you.",
     "[+]",
     "V: The one who asks makes the key. We insert it first.",
     "[+]",
     "V: Don't send. Write down that it has to be sent, in the same commit.",
     "[+]",
     "V: Skip locked: many workers, one list, and nobody waits.",
     "N: One table is left. Next time, the PSP sends us its own books, and we compare. See you in the last lesson."],
    heading="Take these with you")
