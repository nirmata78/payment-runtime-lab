"""Lesson 2: merchants, their accounts, and whose payment it is."""

from course import cinema, key, lesson, note, part, picture, proof, qs, says, setup, slide, sql, table, yours

lesson(
    2, "Who gets the money", ["one to many", "foreign key", "seed data", "NULLS NOT DISTINCT"],
    "Merchants, their accounts, and the lines between tables",
    ["N: Welcome back. Last time, we built one table: the payment. Today, it gets its first neighbours.",
     "N: A customer paid one hundred dollars. Whose money is it now? At the end of this lesson, your tables know the "
     "answer."])

# ── part 1 ──
part(1, "The shop wants its money", ["N: Part one. The shop wants its money."])

picture("Where we are", "Today: the merchant, and its accounts", "map-2",
        ["N: Here's the map again. The payment is done, so it's light blue.",
         "[+]",
         "N: Today, we go to the top left corner.",
         "[+]",
         "N: First the merchant. That's the shop.",
         "[+]",
         "N: Then its accounts. And two new lines."])

picture("The use case", "One hundred dollars, and three parties", "split",
        ["N: So the customer paid one hundred dollars for the lamp. Who has the money now?",
         "[+]",
         "N: Not us. The PSP has it. PSP stands for payment service provider. It's the company that talks to the banks and "
         "charges the card. So the PSP owes us one hundred dollars.",
         "[+]",
         "N: And we owe money to the shop. But not all of it: ninety-seven dollars.",
         "[+]",
         "N: The rest is our fee, three percent. Three dollars.",
         "V: One payment, and three parties. We need a place for each of them."])

slide("The use case", "What do we have to know about a shop?", table(
    ["Question", "So we keep"],
    [["Which shop?", "<code>merchant_id</code>"],
     ["What is our fee?", "<code>fee_bps</code>: 300 means 3 %"],
     ["Where do we send the news?", "<code>webhook_url</code>"],
     ["How does the shop know that the news is from us?", "<code>webhook_secret</code>: we sign with it"]]),
    ["N: Again, we start with the questions.",
     "[+]",
     "N: Which shop? In this project, a shop is called a merchant.",
     "[+]",
     "N: What's our fee? It's stored in basis points. One basis point is a hundredth of a percent. So three hundred means three "
     "percent. It's a whole number again, for the same reason as the cents.",
     "[+]",
     "N: Where do we send the news, when a payment changes? A webhook is an address at the shop that we call.",
     "[+]",
     "N: And how does the shop know that the call is really from us? We sign it, with a secret that only the two of us know."])

# ── part 2 ──
part(2, "Boxes and lines", ["N: Part two. Boxes, and the lines between them."])

slide("Relationships", "Ask the question from both sides", table(
    ["Question", "Answer"],
    [["One merchant: how many payments?", "<b>Many</b>"],
     ["One payment: how many merchants?", "<b>Exactly one</b>"],
     ["One merchant: how many accounts?", "<b>Many</b>"],
     ["One account: how many merchants?", "<b>Exactly one</b>"]]),
    ["N: Two entities, and a line between them. What kind of line is it? You find out by asking the same question twice, once "
     "from each side.",
     "[+]",
     "N: One merchant: how many payments can it have? Many, we hope.",
     "[+]",
     "N: Now the other way round. One payment: how many merchants does it belong to? Exactly one. So this is one to many.",
     "[+]",
     "N: The same with accounts. One merchant has many.",
     "[+]",
     "N: And one account belongs to exactly one merchant.",
     "E: People often ask only the first question. But the second one decides where the column goes."])

picture("Relationships", "The same answers, as a drawing", "chen-merchant",
        ["N: Drawn on paper, it looks like this.",
         "[+]",
         "N: The merchant is a box.",
         "[+]",
         "N: So is the payment.",
         "[+]",
         "N: The diamond is the relationship, and you can read it as a sentence. One merchant receives many payments. The one "
         "and the N are the answers to our two questions.",
         "[+]",
         "N: The account is the third box.",
         "[+]",
         "N: One merchant has many accounts."])

slide("Relationships", "Where does the line live?", table(
    ["Idea", "What happens"],
    [("rej", ["A list of payments in the merchant's row", "The row grows with every sale. Nothing checks the list."]),
     ("rej", ["The shop's name in every payment", "The shop gets a new name, and thousands of rows are wrong."]),
     ("pick", ["<code>merchant_id</code> in every payment", "One small number. PostgreSQL checks that the shop exists."])],
    cls="bt sm mx"),
    ["N: In a table, there are no lines. There are only columns. So where does the line live?",
     "[+]",
     "N: A list of payments, inside the merchant's row? That row grows with every sale, and nothing checks what's in the list.",
     "[+]",
     "N: The name of the shop, in every payment? One day the shop gets a new name, and thousands of rows are wrong.",
     "[+]",
     "N: The ID of the merchant, in every payment. One small number. And PostgreSQL can check that this merchant exists. That's "
     "called a foreign key.",
     "V: The many side carries the key of the one side."])

slide("Accounts", "An account is a label, not a box of money", table(
    ["Type", "How many, for one merchant in dollars", "Its sum says"],
    [["<code>PSP_CLEARING</code>", "One for every PSP. We have two.", "What this PSP owes us"],
     ["<code>MERCHANT_PAYABLE</code>", "One", "What we owe the shop"],
     ["<code>FEE_REVENUE</code>", "One", "What we have earned"]]),
    ["N: Now the accounts. An account in our books is not a bank account. There's no money in it. It's a label, and it says "
     "who owes whom.",
     "[+]",
     "N: PSP clearing: what the PSP owes us. We work with two PSPs, and each of them pays separately. So there are two "
     "accounts of this type.",
     "[+]",
     "N: Merchant payable: what we owe the shop.",
     "[+]",
     "N: And fee revenue: what we've earned.",
     "N: And because you can't add dollars to euros, every currency has its own set."])

picture("The tables", "Three tables, and two foreign keys", "erd-2",
        ["N: And now as tables. What's new today is yellow.",
         "[+]",
         "N: The merchant, with the four columns from our questions.",
         "[+]",
         "N: The account. FK means foreign key: this number has to exist in the merchant table. UK means unique key: these four "
         "columns together exist only once. And the question mark behind a type means that the value may be missing. Only "
         "clearing accounts have a processor.",
         "[+]",
         "N: And the payment gets one new column. That's the whole line.",
         "E: Did you notice what isn't there? The account has no balance. That's on purpose, and lesson four explains why."])

slide("A house rule", "Every row of a merchant says which merchant", note(
    "A refund belongs to a payment, and the payment to a merchant. So we <b>could</b> look it up. We write "
    "<code>merchant_id</code> down anyway, in every table that holds something of a merchant.") + table(
    ["Why", "For example"],
    [["Asking is simple", "All refunds of merchant 42, without a join"],
     ["Growing is possible", "One day, a big merchant can move to a database of its own"]]),
    ["N: One house rule, before we write SQL. Every row that belongs to a merchant says which merchant.",
     "N: Look at a refund. It belongs to a payment, and the payment belongs to a merchant. So we could look it up. We write it "
     "down anyway.",
     "[+]",
     "N: It makes questions simple. All refunds of merchant forty-two, in one table.",
     "[+]",
     "N: And it keeps a door open. If the project outgrows one database, all rows of one merchant can move together. The "
     "architecture plans for exactly that."])

# ── part 3 ──
part(3, "Lines that PostgreSQL checks", ["N: Part three. Lines that PostgreSQL checks. We're back in the cinema."])

cinema("One hall, many screenings", sql("""
CREATE TABLE hall (
  hall_id bigint GENERATED BY DEFAULT AS IDENTITY
          PRIMARY KEY,
  name    text   NOT NULL
);

CREATE TABLE screening (
  screening_id bigint GENERATED ALWAYS AS IDENTITY
               PRIMARY KEY,
  hall_id   bigint      NOT NULL REFERENCES hall,
  starts_at timestamptz NOT NULL
);"""),
    ["N: A cinema has halls, and in every hall there are many screenings. One to many.",
     "N: The hall gets its number from PostgreSQL. That's what identity means: one, two, three, and so on.",
     "N: The screening is the many side, so it carries the key of the hall. The word references makes it a foreign key. And "
     "not null says that a screening without a hall makes no sense."], cls="tight")

setup("""INSERT INTO hall (hall_id, name) VALUES (1, 'Red');
INSERT INTO screening (hall_id, starts_at) VALUES (1, '2027-01-05 20:00+00');""")
cinema("A foreign key guards both ends", sql("""
INSERT INTO screening (hall_id, starts_at)
VALUES (99, '2027-01-05 20:00+00');""") + says("""
ERROR:  insert or update on table "screening" violates
        foreign key constraint "screening_hall_id_fkey"
DETAIL:  Key (hall_id)=(99) is not present in
        table "hall".""", "bad") + sql("""
DELETE FROM hall WHERE name = 'Red';""", late=True) + says("""
ERROR:  update or delete on table "hall" violates
        foreign key constraint "screening_hall_id_fkey"
        on table "screening\"""", "bad"),
    ["N: What does it protect us from? Two things.",
     "[+]",
     "N: You can't show a film in hall ninety-nine, because there is no hall ninety-nine.",
     "[+]",
     "N: And what about the other end? Let's pull down the red hall.",
     "[+]",
     "N: Refused, too. There's still a screening in it.",
     "V: So a row can never point to nothing."], cls="tight")

qs("Pause and think", "You insert hall number 1 <b>by hand</b>. For the next hall, PostgreSQL picks the number. "
                      "Which number does it pick?",
   ["I: Now a question that will save you an evening. You insert the first hall by hand, with the number one. For the next hall, "
    "you let PostgreSQL pick the number. Which number does it pick?",
    "[pause: 4.0]"])

cinema("The counter did not see your number", sql("""
INSERT INTO hall (name) VALUES ('Blue');""") + says("""
ERROR:  duplicate key value violates unique constraint
        "hall_pkey"
DETAIL:  Key (hall_id)=(1) already exists.""", "bad") + sql("""
ALTER TABLE hall ALTER COLUMN hall_id RESTART WITH 100;
INSERT INTO hall (name) VALUES ('Blue');""", late=True) + says("""
ALTER TABLE
INSERT 0 1"""),
    ["N: One. And that number is taken.",
     "[+]",
     "N: The counter behind the column doesn't look at the table. It only knows how often it was asked. Nobody asked it for the "
     "red hall, so it starts with one.",
     "[+]",
     "N: The repair: tell the counter to go on from one hundred.",
     "[+]",
     "N: Now the low numbers belong to us, and the rest belongs to the counter.",
     "N: You'll need this today. Test data often has fixed numbers, like merchant forty-two."], cls="tight")

cinema("A column that comes later", sql("""
ALTER TABLE hall ADD COLUMN seats integer NOT NULL;""") + says("""
ERROR:  column "seats" of relation "hall" contains null
        values""", "bad") + sql("""
ALTER TABLE hall ADD COLUMN seats integer;
UPDATE hall SET seats = 120;
ALTER TABLE hall ALTER COLUMN seats SET NOT NULL;""", late=True) + says("""
ALTER TABLE
UPDATE 2
ALTER TABLE"""),
    ["N: Sometimes a table exists already, and it needs one more column. That's alter table.",
     "[+]",
     "N: But this one is refused. There are two halls in the table, and nobody said how many seats they have. So they would be "
     "null, and we just said not null.",
     "[+]",
     "N: The way out has three steps. Add the column. Fill it. Then make it strict.",
     "[+]",
     "N: That works.",
     "N: On an empty table, the first version works at once. That's your situation today."], cls="tight")

cinema("Two unknowns are never the same", sql("""
CREATE TABLE discount (
  code    text NOT NULL,
  hall_id bigint REFERENCES hall, -- NULL: every hall
  UNIQUE (code, hall_id)
);
INSERT INTO discount
VALUES ('KIDS', NULL), ('KIDS', NULL);""") + says("""
INSERT 0 2""", "odd") + sql("""
UNIQUE NULLS NOT DISTINCT (code, hall_id)""", run=False, late=True),
    ["N: Next: unique. A discount code should exist only once for each hall. And if it's valid everywhere, the hall is null.",
     "N: So we insert the same discount twice.",
     "[+]",
     "N: Both are accepted! Remember null from lesson one: it means that we don't know. Are two unknown halls the same hall? "
     "PostgreSQL says: I don't know. And so they aren't duplicates.",
     "[+]",
     "N: Three more words change that. Nulls not distinct: treat two nulls as equal. Now the second one is refused."],
    cls="tight")
setup("""DROP TABLE discount;
CREATE TABLE discount (code text NOT NULL, hall_id bigint REFERENCES hall, UNIQUE NULLS NOT DISTINCT (code, hall_id));
CREATE TABLE show_kind (kind text NOT NULL CHECK (kind IN ('2D', '3D')), glasses text, CHECK ((kind = '3D') = (glasses IS NOT NULL)));""")
proof("INSERT INTO discount VALUES ('KIDS', NULL), ('KIDS', NULL);", 'ERROR: duplicate key value violates unique constraint "discount_code_hall_id_key"')
proof("INSERT INTO show_kind VALUES ('3D', 'red'), ('2D', NULL);", "INSERT 0 2")
proof("INSERT INTO show_kind VALUES ('3D', NULL);", 'ERROR: new row for relation "show_kind" violates check constraint "show_kind_check"')
proof("INSERT INTO show_kind VALUES ('2D', 'red');", 'ERROR: new row for relation "show_kind" violates check constraint "show_kind_check"')

cinema("Both, or neither", sql("""
kind    text NOT NULL CHECK (kind IN ('2D', '3D')),
glasses text,
CHECK ((kind = '3D') = (glasses IS NOT NULL))""", run=False) + table(
    ["Film", "Glasses", "Left = right", "Accepted?"],
    [["3D", "red", "true = true", "yes"],
     ["3D", "none", "true = false", "<b>no</b>"],
     ["2D", "red", "false = true", "<b>no</b>"],
     ["2D", "none", "false = false", "yes"]]),
    ["N: And one more pattern. A film in three D needs glasses, and a normal film has none. Both, or neither. How do you write "
     "that as one rule?",
     "N: On the left side: is it three D? On the right side: are there glasses? Both sides are yes or no. And the rule says: they "
     "must be equal.",
     "[+]",
     "N: Three D with glasses: yes equals yes. Fine.",
     "[+]",
     "N: Three D without glasses: refused.",
     "[+]",
     "N: Two D with glasses: refused.",
     "[+]",
     "N: And two D without glasses is fine again."], cls="tight")

setup("""INSERT INTO screening (hall_id, starts_at) SELECT hall_id, '2027-01-06 20:00+00' FROM hall WHERE name = 'Red';""")
cinema("Count what is not there", sql("""
SELECT name, count(*) AS rows,
       count(screening_id) AS screenings
FROM hall LEFT JOIN screening USING (hall_id)
GROUP BY name ORDER BY name;""") + says("""
 name | rows | screenings
------+------+------------
 Blue |    1 |          0
 Red  |    2 |          2""", "odd"),
    ["N: Last one: a question to two tables. How many screenings does each hall have?",
     "N: A normal join would drop the blue hall, because it has no screening. A left join keeps every hall, and fills the "
     "missing side with nulls.",
     "[+]",
     "N: Now look at the numbers. The blue hall has no screening, but count star says one. It counts rows, and the left join "
     "made a row for it. Count with a column name counts only the values that aren't null. That's the zero we want."],
    cls="tight")

# ── part 4 ──
part(4, "Merchants, accounts, and test data", ["N: Part four. It's your turn."])

qs("On paper", "A merchant sells in <b>dollars and in euros</b>. We use <b>two PSPs</b>. How many accounts does it need?",
   ["N: First on paper. A merchant sells in dollars and in euros. We work with two PSPs. How many accounts does it need? Draw "
    "them, and give each one its type, its currency, and its PSP if it has one.",
    "[pause: 3.0]",
    "N: The answer is on the lesson page."])

yours("Then in SQL: two tables, one column, and test data", table(
    ["What", "The rules"],
    [["<code>merchant</code>", "A fee from 0 to 10000 basis points. Nothing is missing."],
     ["<code>account</code>", "Three types. A PSP on clearing accounts, and only there. Every account exists once."],
     ["<code>payment</code>", "Gets its <code>merchant_id</code>"],
     ["Test data", "Merchant 42 with a fee of 3 %, and its four accounts in dollars"]]),
    ["N: Then in SQL. Four things.",
     "[+]",
     "N: The merchant. Its fee is between zero and one hundred percent.",
     "[+]",
     "N: The account, with its three types. A PSP on clearing accounts, and only there. You've just seen that pattern. And no "
     "account exists twice, not even one with a null in it.",
     "[+]",
     "N: The payment gets its merchant.",
     "[+]",
     "N: And test data: merchant forty-two, with its four accounts in dollars. Later merchants get their number from PostgreSQL, "
     "so think of the counter."])

yours("Why a second file?", table(
    ["File", "What it does"],
    [["<code>1_payment.sql</code>", "Creates <code>payment</code>. It has already run."],
     ["<code>2_merchant_account.sql</code>", "Creates two tables, and <b>changes</b> <code>payment</code>"],
     ["<code>q2_accounts.sql</code>", "How many accounts does each merchant have? Zero counts too."]]),
    ["N: You might want to open the first file and just add the column there. Please don't.",
     "[+]",
     "N: In a real project, that file has already run, on databases with real data. It won't run again.",
     "[+]",
     "N: So the second file changes what the first one made. This is called a migration, and it's how this project will "
     "build its database, too.",
     "[+]",
     "N: And the query: how many accounts does each merchant have? A merchant without accounts is on the list as well, with a "
     "zero."], kicker="How this works")

key("Lesson 2 in three lines", [
    "Ask from <b>both sides</b>. The many side carries the key.",
    "Two NULLs are not equal, so <code>UNIQUE</code> lets them pass. <code>NULLS NOT DISTINCT</code> doesn't.",
    "Fixed IDs in test data? Then <b>move the counter</b>."],
    ["N: Three things to take with you.",
     "[+]",
     "V: Ask from both sides. The many side carries the key.",
     "[+]",
     "V: Two nulls are not equal, so unique lets them pass, unless you say nulls not distinct.",
     "[+]",
     "V: If your test data has fixed numbers, move the counter.",
     "N: Next time, the PSP doesn't answer. Was the card charged, or not? See you in lesson three."],
    heading="Take these with you")
