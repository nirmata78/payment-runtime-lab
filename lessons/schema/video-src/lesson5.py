"""Lesson 5: rules that PostgreSQL checks at the commit, and a journal that nobody can change."""

from course import cards, cinema, key, lesson, part, picture, proof, qs, says, setup, slide, sql, table, yours

lesson(
    5, "Rules that hold at the commit", ["deferred trigger", "append-only", "roles", "GRANT", "TRUNCATE"],
    "How PostgreSQL protects the books, even from us",
    ["N: Welcome to lesson five. No new tables today. Today we protect the ones that we have.",
     "N: This lesson is the reason why the whole project is so strict. If the books are wrong, nothing else matters."])

# ── part 1 ──
part(1, "One cent is missing", ["N: Part one. One cent is missing."])

picture("Where we are", "Today: the rules of the journal", "map-5",
        ["N: We stay in the top right corner.",
         "[+]",
         "N: All seven tables are built.",
         "[+]",
         "N: The journal transaction gets its rules.",
         "[+]",
         "N: And so do the entries. There's nothing new to draw, but a lot to protect."])

slide("The use case", "Somebody wrote 299 instead of 300", table(
    ["Account", "It should be", "The new version writes"],
    [["<code>PSP_CLEARING</code>", "+10000", "+10000"],
     ["<code>MERCHANT_PAYABLE</code>", "−9700", "−9700"],
     ["<code>FEE_REVENUE</code>", "−300", "<b>−299</b>"],
     ["together", "0", "<b>1</b>"]]),
    ["N: It's Friday, and there's a new version of our service. It has a small bug.",
     "[+]",
     "N: The PSP has one hundred dollars for us. Correct.",
     "[+]",
     "N: Ninety-seven belong to the shop. Correct.",
     "[+]",
     "N: And our fee is two hundred and ninety-nine cents. Somebody rounded twice.",
     "[+]",
     "N: One cent is left over. Nobody notices. But after a million payments, that's ten thousand dollars that nobody can explain."])

qs("Pause and think", "Can a <code>CHECK</code> on <code>journal_entry</code> stop this?",
   ["I: In lesson one, we stopped bad rows with a check. Can a check on the journal entry stop this one?",
    "[pause: 4.0]"])

slide("The use case", "Every single row is fine", cards(
    ("", "What a CHECK sees", "One row: <b>−299</b>. That is a perfectly good number."),
    ("red", "What is wrong", "The <b>three rows together</b>. No single row knows about the others.")),
    ["N: No, it can't.",
     "[+]",
     "N: A check looks at one row. Minus two hundred and ninety-nine? That's a fine number. It's a whole number, and it isn't "
     "zero.",
     "[+]",
     "N: The mistake isn't in a row. It's in the three rows together. So we need a rule that looks at a whole envelope."])

# ── part 2 ──
part(2, "Where can a rule live?", ["N: Part two. Where can a rule live?"])

slide("Rules", "The more a rule has to see, the bigger the tool", table(
    ["The rule is about", "The tool", "For example"],
    [["one value", "<code>NOT NULL</code>, <code>CHECK</code>", "The amount is above 0."],
     ["one row", "<code>CHECK</code>", "A reason, but only if it is declined"],
     ["all rows of a table", "<code>UNIQUE</code>, partial index", "One live charge for each payment"],
     ["two tables", "<code>REFERENCES</code>", "Every attempt has its payment."],
     ["a whole transaction", "<b>a trigger at the commit</b>", "Every envelope adds up to 0."]]),
    ["N: You've already used four kinds of rules. Let's sort them.",
     "[+]",
     "N: A rule about one value: not null, or a check.",
     "[+]",
     "N: A rule about one row, with several columns: a check as well.",
     "[+]",
     "N: A rule about all rows of a table: unique.",
     "[+]",
     "N: About two tables: a foreign key.",
     "[+]",
     "N: And today's rule is about everything that happens between begin and commit. For that, we write a trigger. That's a small "
     "function that PostgreSQL runs by itself.",
     "V: Always take the smallest tool that can see enough."])

picture("Rules", "When is the right moment to check?", "at-commit",
        ["N: But when should it run?",
         "[+]",
         "N: Here's one transaction, from begin to commit.",
         "[+]",
         "N: The first slip goes in: ten thousand. The sum is ten thousand.",
         "[+]",
         "N: The second one. Now the sum is three hundred.",
         "[+]",
         "N: The third one. Zero!",
         "[+]",
         "N: If we check after every row, the very first slip is refused. A good envelope never gets a chance.",
         "[+]",
         "N: So we wait. At the commit, the envelope is finished, and then we look. If it's wrong, the whole transaction is gone, "
         "as if it had never happened.",
         "V: That's called deferred: check later, at the commit."])

slide("Rules", "Four ways to break an envelope", table(
    ["What went wrong", "How do we notice?"],
    [["It is a cent short.", "The sum is not 0."],
     ["It has only one slip.", "The sum can't be 0, because a slip is never 0."],
     ["It mixes dollars and euros.", "The sum <b>may be</b> 0. So count the currencies, too."],
     ["It is empty.", "Nobody wrote a slip. So a trigger on the slips <b>never runs</b>."]]),
    ["N: What can be wrong with an envelope? Four things.",
     "[+]",
     "N: It's a cent short. The sum tells us.",
     "[+]",
     "N: It has only one slip. The sum tells us that, too. One slip alone can only be zero if it says zero, and that's forbidden.",
     "[+]",
     "N: It mixes currencies. Plus one hundred dollars, and minus one hundred euros. The sum is zero, and it's still nonsense. "
     "So we also count the currencies.",
     "[+]",
     "N: And the sneaky one: the envelope is empty. If the trigger waits for slips, and nobody writes a slip, it never runs. We'll "
     "see that one at work in a minute."])

slide("Rights", "Two people with two keys", cards(
    ("", "The owner", "<code>ledger_java_owner</code><br>Builds the tables. Comes when there is a new version."),
    ("grn", "The service", "<code>ledger_java_app</code><br>Works every day. Gets <b>only</b> the rights it needs.")),
    ["N: Now the second half of the protection: rights.",
     "N: In this project, two different users log in to the database.",
     "[+]",
     "N: The owner builds the tables. It comes when there's a new version, and then it leaves.",
     "[+]",
     "N: The service works there every day. At first, it may do nothing at all. It can't even read. So we decide what it gets.",
     "V: What the service isn't allowed to do, a bug in the service can't do either."])

slide("Rights", "What does the service need?", table(
    ["Tables", "Read", "Insert", "Update", "Delete"],
    [["<code>merchant</code>, <code>account</code>", "yes", "", "", ""],
     ["<code>payment</code>, <code>refund</code>, <code>payment_attempt</code>", "yes", "yes", "yes", ""],
     ["<code>journal_txn</code>, <code>journal_entry</code>", "yes", "yes", "<b>no!</b>", "<b>no!</b>"]]),
    ["N: What does it need?",
     "[+]",
     "N: Merchants and accounts: it only reads them. We put them there, with the test data.",
     "[+]",
     "N: Payments, refunds and attempts: it writes them, and it moves them from state to state. So it needs update as well. But "
     "it never deletes a payment.",
     "[+]",
     "N: And the journal: read, and insert. That's all. In lesson four, we said that nobody uses an eraser. Now we take the "
     "eraser away."])

# ── part 3 ──
part(3, "Rules for a whole transaction", ["N: Part three. Rules for a whole transaction. Back to the cinema."])

setup("""CREATE TABLE party (party_id bigint PRIMARY KEY, people integer NOT NULL CHECK (people > 0));
CREATE TABLE party_seat (party_id bigint NOT NULL REFERENCES party, seat_no integer NOT NULL, PRIMARY KEY (party_id, seat_no));""")
cinema("Three friends need three seats", sql("""
CREATE FUNCTION check_party() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  IF (SELECT count(*) FROM party_seat
      WHERE party_id = NEW.party_id)
  <> (SELECT people FROM party
      WHERE party_id = NEW.party_id) THEN
    RAISE EXCEPTION 'party %: wrong number of seats',
      NEW.party_id;
  END IF;
  RETURN NULL;
END $$;"""),
    ["N: Three friends want to sit together. The table party says how many people they are. The table party seat has one row for "
     "each seat. The rule: a party of three has three seats. Not two, not four.",
     "N: This is the function that checks it. New is the row that was just inserted, and it tells us which party to look at. The "
     "function counts the seats, and compares them with the people.",
     "N: If they don't match, it raises an exception. That's an error, and it stops the transaction."], cls="tight")

cinema("Check it at the commit", sql("""
CREATE CONSTRAINT TRIGGER party_is_seated
AFTER INSERT ON party_seat
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION check_party();""") + sql("""
BEGIN;
INSERT INTO party VALUES (1, 3);
INSERT INTO party_seat VALUES (1, 7), (1, 8);
COMMIT;""", late=True) + says("""
INSERT 0 1
INSERT 0 2
ERROR:  party 1: wrong number of seats""", "bad"),
    ["N: And this is the trigger that calls it. After insert on party seat. And then the important line: deferrable, initially "
     "deferred. That means: not now. At the commit.",
     "[+]",
     "N: Let's try it with three people and only two seats.",
     "[+]",
     "N: Look at the order. The inserts are fine. The error comes at the commit. And then everything is gone, the party "
     "included."], cls="tight")
proof("SELECT count(*) FROM party;", """
 count
-------
     0""")
proof("""BEGIN; INSERT INTO party VALUES (1, 3); INSERT INTO party_seat VALUES (1, 7); INSERT INTO party_seat VALUES (1, 8);
INSERT INTO party_seat VALUES (1, 9); COMMIT;""", "BEGIN INSERT 0 1 INSERT 0 1 INSERT 0 1 INSERT 0 1 COMMIT")

qs("Pause and think", "Now a party of four, and <b>no seat at all</b>. What happens at the commit?",
   ["I: Now a party of four people comes, and nobody books a seat for them. Not one. What happens at the commit?",
    "[pause: 4.0]"])

cinema("The empty envelope", sql("""
INSERT INTO party VALUES (3, 4);""") + says("""
INSERT 0 1""", "odd") + sql("""
CREATE CONSTRAINT TRIGGER party_not_empty
AFTER INSERT ON party
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION check_party();

INSERT INTO party VALUES (4, 4);""", late=True) + says("""
CREATE TRIGGER
ERROR:  party 4: wrong number of seats""", "bad"),
    ["N: We insert the party, and only the party.",
     "[+]",
     "N: Accepted. Four people, and nowhere to sit. The trigger is on the seats, and nobody inserted a seat. So nobody asked.",
     "[+]",
     "N: The repair: a second trigger, this time on the party. It can use the same function, because both tables have a party ID.",
     "[+]",
     "N: Now it's refused.",
     "V: A trigger only wakes up if somebody touches its table."], cls="tight")

setup("""CREATE TABLE door_log (who text NOT NULL, at timestamptz NOT NULL DEFAULT now());
INSERT INTO door_log (who) VALUES ('Mo'), ('Ada');
DROP ROLE IF EXISTS cinema_app;
CREATE ROLE cinema_app;""")
cinema("A log that only grows", sql("""
GRANT SELECT, INSERT ON door_log TO cinema_app;""") + sql("""
SET ROLE cinema_app;
INSERT INTO door_log (who) VALUES ('Lin');
DELETE FROM door_log;""", late=True) + says("""
SET
INSERT 0 1
ERROR:  permission denied for table door_log""", "bad"),
    ["N: Next: a table that only grows. The cinema has a log at the back door. It says who came in, and when. Nobody should ever "
     "change it.",
     "N: The first guard is a right that we don't give. The service gets select and insert. Nothing else.",
     "[+]",
     "N: Now we act as the service.",
     "[+]",
     "N: Somebody comes in: fine. Then we try to clean up the log: permission denied."], cls="tight")

setup("RESET ROLE;")
cinema("And the owner?", sql("""
CREATE FUNCTION refuse_change() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION '% on % is not allowed',
    TG_OP, TG_TABLE_NAME;
END $$;
CREATE TRIGGER door_log_only_grows
BEFORE UPDATE OR DELETE OR TRUNCATE ON door_log
FOR EACH STATEMENT EXECUTE FUNCTION refuse_change();""") + sql("""
DELETE FROM door_log;""", late=True) + says("""
ERROR:  DELETE on door_log is not allowed""", "bad"),
    ["N: But the owner of a table may do everything. You can take a right away from the owner, but the owner can simply take it "
     "back. And one day, the owner is you, late at night, in the wrong window.",
     "N: So there's a second guard: a trigger that always says no. It runs before the change, and it doesn't care who you are.",
     "[+]",
     "N: Now we're the owner.",
     "[+]",
     "N: Not allowed."], cls="tight")

setup("""CREATE TABLE door_log_2 AS SELECT * FROM door_log;
CREATE TRIGGER only_rows BEFORE UPDATE OR DELETE ON door_log_2 FOR EACH ROW EXECUTE FUNCTION refuse_change();""")
proof("DELETE FROM door_log_2;", "ERROR: DELETE on door_log_2 is not allowed")
proof("TRUNCATE door_log_2; SELECT count(*) FROM door_log_2;", """
TRUNCATE TABLE
 count
-------
     0""")
proof("TRUNCATE door_log;", "ERROR: TRUNCATE on door_log is not allowed")
proof("UPDATE door_log SET who = 'nobody' WHERE false;", "ERROR: UPDATE on door_log is not allowed")
setup("DROP OWNED BY cinema_app; DROP ROLE cinema_app;")
cinema("Truncate uses the back door", table(
    ["The trigger runs", "<code>DELETE</code>", "<code>TRUNCATE</code>"],
    [["<code>FOR EACH ROW</code>", "refused", "<b>empties the table!</b>"],
     ["<code>FOR EACH STATEMENT</code>,<br>and <code>TRUNCATE</code> is on its list", "refused", "refused"]]),
    ["N: One trap. There are two ways to empty a table. Delete goes through the rows, one by one. Truncate throws the whole table "
     "away at once. It doesn't look at a single row.",
     "[+]",
     "N: So a trigger for each row stops delete, but truncate walks right past it.",
     "[+]",
     "N: A trigger for each statement can stop both. But you have to put truncate on its list."])

slide("The technique", "What if somebody gets past all of it?", table(
    ["Guard", "It stops"],
    [["The rights", "The service, and every bug in it"],
     ["The triggers", "The owner, by mistake"],
     ["An audit query, every night", "Nothing. But it <b>finds</b> whatever got through."]]),
    ["N: Is that safe now? Let's be honest.",
     "[+]",
     "N: The rights stop the service, and every bug in it.",
     "[+]",
     "N: The triggers stop the owner, if it's a mistake. But an owner who really wants to can switch a trigger off.",
     "[+]",
     "N: So there's a third guard. It stops nothing, but it looks at everything. An audit query goes through the whole journal, "
     "and lists every envelope that's broken. You wrote the core of it in lesson four."])

# ── part 4 ──
part(4, "Protect the journal", ["N: Part four. It's your turn."])

yours("First on paper: where does each rule live?", table(
    ["Rule", "Tool?"],
    [["A refund belongs to a payment that exists.", "?"],
     ["Refunds never go above the amount of the payment.", "?"],
     ["No account exists twice.", "?"],
     ["All slips of an envelope have the same currency.", "?"],
     ["The fee is right.", "?"]]),
    ["N: First on paper. Five rules of the project. Which tool can check each of them?",
     "[+]",
     "N: A refund belongs to a payment.",
     "[+]",
     "N: Refunds never go above the amount.",
     "[+]",
     "N: No account exists twice.",
     "[+]",
     "N: One envelope, one currency.",
     "[+]",
     "N: And the fee is right. Be careful with that one. Think of an envelope with a fee of four dollars instead of three. Does "
     "it add up to zero?"])

yours("Then in SQL: 5_ledger_rules.sql", table(
    ["Protect", "What must be refused"],
    [["Every envelope", "A cent short, a single slip, two currencies, or empty"],
     ["The journal", "<code>UPDATE</code>, <code>DELETE</code> and <code>TRUNCATE</code>, by the service <b>and</b> by the owner"],
     ["Everything else", "The service gets the rights from the table before, and no more"]]),
    ["N: Then in SQL. One file, with three jobs.",
     "[+]",
     "N: Every envelope balances, or it doesn't get in. You've seen the four ways to break it.",
     "[+]",
     "N: The journal only grows. For the service, and for the owner.",
     "[+]",
     "N: And the service gets its rights. No more than it needs.",
     "N: When the check passes, look at issue six again. You've just met two of its three acceptance criteria. And the third one, "
     "you did in lesson three."])

yours("Optional: be the auditor", cards(
    ("", "The query", "<code>q5_audit.sql</code> lists <b>every broken envelope</b>, as if there were no triggers"),
    ("amb", "The hard part", "An empty envelope has no slips. How do you find something that <b>isn't there</b>?")),
    ["N: And if you want more, be the auditor.",
     "[+]",
     "N: Write one query that finds all broken envelopes. The check switches your triggers off, and plants four of them.",
     "[+]",
     "N: Three are easy. The empty one is harder, because it has no slips to group. But you know how to count what isn't there."])

key("Lesson 5 in three lines", [
    "A rule about a whole transaction runs at the <b>commit</b>.",
    "A trigger on the slips never sees an <b>empty envelope</b>.",
    "What the service may not do, <b>a bug</b> in the service can't do."],
    ["N: Three things to take with you.",
     "[+]",
     "V: A rule about a whole transaction runs at the commit.",
     "[+]",
     "V: A trigger on the slips never sees an empty envelope.",
     "[+]",
     "V: What the service may not do, a bug in the service can't do either.",
     "N: Next time, it's the shop that loses the connection. It never gets our answer, so it asks again. See you in lesson six."],
    heading="Take these with you")
