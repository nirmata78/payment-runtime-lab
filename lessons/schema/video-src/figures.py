"""Every diagram of the lessons. draw(folder) writes the SVGs, with the order in which the videos reveal their parts."""

import json
import pathlib
import re
import shutil
import tempfile

import course  # noqa: F401  (finds the kit)
import erdsvg
import seqsvg
import statesvg
from figsvg import L, R, T, svgdoc
from gtheme import BLUE, BLUE_BG, GREEN, GREEN_BG, GREY, INK, MUTED, RED, RED_BG, SOFT, WHITE, YELLOW_BG

STAGE = (1800, 860)  # what a diagram-only slide has room for
MONO = "'Roboto Mono', monospace"
FIGURES = {}


def figure(f):
    FIGURES[f.__name__.replace("_", "-")] = f
    return f


class Steps:
    """A hand-made figure: each add() is one step of the reveal, unless it joins the step before."""

    def __init__(self, w=STAGE[0], h=STAGE[1]):
        self.w, self.h, self.body, self.steps = w, h, [], []

    def add(self, *svg, same=False):
        name = f"g{len(self.body)}"
        self.body.append(f'<g data-k="{name}">{"".join(svg)}</g>')
        if same and self.steps:
            self.steps[-1].append(name)
        else:
            self.steps.append([name])

    def save(self, path):
        path = pathlib.Path(path)
        path.write_text(svgdoc(self.w, self.h, "".join(self.body)), encoding="utf-8")
        path.with_suffix(".steps.json").write_text(json.dumps(self.steps), encoding="utf-8")


def mono(x, y, s, size=26, fill=INK, w=700, anchor="middle"):
    return T(x, y, s, size, fill, w, anchor).replace("Inter, Roboto, sans-serif", MONO)


def arrow(x1, y1, x2, y2, col=INK, sw=3):
    """A straight arrow, horizontal or vertical."""
    if y1 == y2:
        d = 1 if x2 > x1 else -1
        head = f"M{x2},{y2} l{-16 * d},-9 v18 z"
    else:
        d = 1 if y2 > y1 else -1
        head = f"M{x2},{y2} l-9,{-16 * d} h18 z"
    return L(x1, y1, x2, y2, col, sw) + f'<path d="{head}" fill="{col}"/>'


def path(points, col=MUTED, sw=2.4, dash=False):
    d = "M" + " L".join(f"{x},{y}" for x, y in points)
    return f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{sw}"{" stroke-dasharray=\"9 7\"" if dash else ""}/>'


# ── the map: all ten tables, and how far we are ──

BOX_W, BOX_H = 330, 96
MAP = {  # table: (x, y, lesson that builds it)
    "merchant": (40, 50, 2),
    "account": (500, 50, 2),
    "journal_entry": (960, 50, 4),
    "journal_txn": (1420, 50, 4),
    "payment": (40, 350, 1),
    "refund": (500, 350, 3),
    "payment_attempt": (960, 350, 3),
    "outbox_event": (40, 650, 6),
    "idempotency_key": (500, 650, 6),
    "recon_break": (960, 650, 7),
}
LINES = [  # from, to, points, (label, x, y) at each end, dashed
    ("merchant", "account", [(370, 98), (500, 98)], ("1", 388, 84), ("N", 482, 84), False),
    ("account", "journal_entry", [(830, 98), (960, 98)], ("1", 848, 84), ("N", 942, 84), False),
    ("journal_txn", "journal_entry", [(1420, 98), (1290, 98)], ("1", 1402, 84), ("N", 1310, 84), False),
    ("merchant", "payment", [(160, 146), (160, 350)], ("1", 142, 176), ("N", 142, 336), False),
    ("payment", "refund", [(370, 398), (500, 398)], ("1", 388, 384), ("N", 482, 384), False),
    ("refund", "payment_attempt", [(830, 398), (960, 398)], ("1", 848, 384), ("N", 942, 384), False),
    ("payment", "payment_attempt", [(290, 350), (290, 250), (1125, 250), (1125, 350)], ("1", 272, 336), ("N", 1107, 336), False),
    ("payment_attempt", "journal_txn", [(1290, 398), (1585, 398), (1585, 146)], ("1", 1310, 384), ("0..1", 1622, 178), False),
    ("payment", "outbox_event", [(205, 446), (205, 650)], ("1", 187, 476), ("N", 187, 636), False),
    ("payment_attempt", "idempotency_key", [(1040, 446), (1040, 548), (665, 548), (665, 650)], ("1", 1022, 476), ("0..1", 634, 636), False),
    ("payment_attempt", "recon_break", [(1200, 446), (1200, 650)], None, None, True),
]


def _box(name, style):
    x, y, _ = MAP[name]
    fill, stroke, text, width = {
        "later": (SOFT, GREY, MUTED, 2),
        "empty": (SOFT, GREY, MUTED, 2),
        "done": (BLUE_BG, BLUE, INK, 3),
        "new": (BLUE, BLUE, WHITE, 3),
    }[style]
    label = "" if style == "empty" else mono(x + BOX_W / 2, y + BOX_H / 2 + 9, name, 28, text)
    return R(x, y, BOX_W, BOX_H, fill, stroke, sw=width) + label


def _line(line, col, labelled=True):
    a, b, points, start, end, dash = line
    ends = (start, end) if start and labelled else ()
    labels = "".join(T(x, y, s, 24, RED if col != GREY else GREY, 700, "middle") for s, x, y in ends)
    return path(points, col, 2.8 if col != GREY else 2, dash) + labels


def draw_map(folder, n):
    """The tables of lesson n light up on top of the grey plan; earlier ones are already blue."""
    f = Steps(*STAGE)
    known = {t for t, (_, _, k) in MAP.items() if k < n}
    today = [t for t, (_, _, k) in MAP.items() if k == n] or ["journal_txn", "journal_entry"]  # lesson 5: their rules
    known -= set(today)
    arriving = [x for x in LINES if {x[0], x[1]} <= known | set(today) and not {x[0], x[1]} <= known]
    base = [_line(x, MUTED if {x[0], x[1]} <= known else GREY, x not in arriving) for x in LINES]
    base += [_box(t, "done" if t in known else "empty" if t in today else "later") for t in MAP]
    base += [R(1420, 640, 36, 28, BLUE, BLUE, 5), T(1472, 663, "today", 26), R(1420, 688, 36, 28, BLUE_BG, BLUE, 5),
             T(1472, 711, "from earlier lessons", 26), R(1420, 736, 36, 28, SOFT, GREY, 5), T(1472, 759, "later", 26)]
    f.add(*base)
    shown = set(known)
    for t in today:
        shown.add(t)
        lines = [_line(x, INK) for x in LINES if t in (x[0], x[1]) and {x[0], x[1]} <= shown]
        f.add(*lines, _box(t, "new"))
    f.save(folder / f"map-{n}.svg")


@figure
def maps(folder):
    for n in range(1, 8):
        draw_map(folder, n)
    f = Steps(*STAGE)
    order = [("merchant", "account"), ("payment",), ("payment_attempt", "refund"), ("journal_txn", "journal_entry"),
             ("idempotency_key",), ("outbox_event",), ("recon_break",)]
    shown = set()
    for group in order:
        before = set(shown)
        shown |= set(group)
        lines = [_line(x, INK) for x in LINES if {x[0], x[1]} <= shown and not {x[0], x[1]} <= before]
        f.add(*lines, *(_box(t, "done") for t in group))
    f.save(folder / "map-all.svg")


# ── the tables: one definition for the videos and for the pages ──

UUID, INT, TEXT, TIME, DATE = "uuid", "bigint", "text", "timestamptz", "date"
TABLES = {
    "merchant": [("merchant_id", INT, "PK"), ("fee_bps", "integer", ""), ("webhook_url", TEXT, ""), ("webhook_secret", TEXT, "")],
    "account": [("account_id", INT, "PK"), ("merchant_id", INT, "FK,UK"), ("type", TEXT, "UK"), ("currency", TEXT, "UK"),
                ("processor", TEXT + "?", "UK")],
    "payment": [("payment_id", UUID, "PK"), ("merchant_id", INT, "FK"), ("amount_minor", INT, ""), ("currency", TEXT, ""),
                ("state", TEXT, ""), ("decline_reason", TEXT + "?", ""), ("refunded_minor", INT, ""), ("version", INT, ""),
                ("created_at", TIME, ""), ("updated_at", TIME, "")],
    "refund": [("refund_id", UUID, "PK"), ("payment_id", UUID, "FK"), ("merchant_id", INT, "FK"), ("amount_minor", INT, ""),
               ("state", TEXT, ""), ("decline_reason", TEXT + "?", ""), ("created_at", TIME, ""), ("updated_at", TIME, "")],
    "payment_attempt": [("attempt_ref", UUID, "PK"), ("payment_id", UUID, "FK"), ("refund_id", UUID + "?", "FK"),
                        ("merchant_id", INT, "FK"), ("kind", TEXT, ""), ("processor", TEXT, ""), ("processor_ref", TEXT + "?", ""),
                        ("state", TEXT, ""), ("next_inquire_at", TIME + "?", ""), ("resolved_at", TIME + "?", ""),
                        ("settled_at", TIME + "?", ""), ("created_at", TIME, "")],
    "journal_txn": [("txn_id", INT, "PK"), ("attempt_ref", UUID, "FK,UK"), ("merchant_id", INT, "FK"), ("kind", TEXT, ""),
                    ("created_at", TIME, "")],
    "journal_entry": [("entry_id", INT, "PK"), ("txn_id", INT, "FK"), ("account_id", INT, "FK"), ("merchant_id", INT, "FK"),
                      ("signed_minor", INT, "")],
    "idempotency_key": [("merchant_id", INT, "PK,FK"), ("idem_key", TEXT, "PK"), ("request_hash", "bytea", ""), ("state", TEXT, ""),
                        ("attempt_ref", UUID + "?", "FK,UK"), ("response_status", "integer?", ""), ("response_body", TEXT + "?", ""),
                        ("created_at", TIME, ""), ("expires_at", TIME, "")],
    "outbox_event": [("event_id", UUID, "PK"), ("merchant_id", INT, "FK"), ("payment_id", UUID, "FK"), ("event_type", TEXT, ""),
                     ("payload", "jsonb", ""), ("status", TEXT, ""), ("attempts", "integer", ""), ("next_attempt_at", TIME, ""),
                     ("created_at", TIME, "")],
    "recon_break": [("break_id", INT, "PK"), ("processor", TEXT, "UK"), ("settlement_date", DATE, "UK"), ("attempt_ref", UUID, "UK"),
                    ("break_type", TEXT, "UK"), ("ledger_minor", INT + "?", ""), ("psp_minor", INT + "?", ""), ("owner", TEXT, ""),
                    ("status", TEXT, ""), ("sla_due_at", TIME, ""), ("created_at", TIME, "")],
}


def cols(table, *names, stage=None, flags=None):
    """The columns of a table, all or only the named ones. stage: {column: the step of a staged diagram}."""
    rows = [c for c in TABLES[table] if not names or c[0] in names]
    assert not names or len(rows) == len(names), f"{table} has no column like that: {names}"
    rows = [(n, t, (flags or {}).get(n, f)) for n, t, f in rows]
    return [(*c, stage[c[0]]) if stage and c[0] in stage else c for c in rows]


def erd(w, h, size, stages=("base",)):
    return erdsvg.ERD(w, h, size=size, check=True, stages=stages)


def joined(d, a, b, column, x, side="l", n="N"):
    """A relation from a's column to b's, along a vertical line at x."""
    y1, y2 = (d.anchor(t, f"{side}:@{column}")[1] for t in (a, b))
    d.rel(a, b, "1", n, src=f"{side}:@{column}", dst=f"{side}:@{column}", via=[(x, y1), (x, y2)])


def over(d, a, b, column, top, x):
    """A relation from a to b's column that passes above the tables between them."""
    ax, _ = d.anchor(a, "t:0.8")
    _, y = d.anchor(b, f"l:@{column}")
    d.rel(a, b, "1", "N", src="t:0.8", dst=f"l:@{column}", via=[(ax, top), (x, top), (x, y)])


def nudge(path, by):
    """Move the labels `0..1` sideways. The kit puts the middle of a label 16 px from the table, and this one is wider."""
    text, n = re.subn(r'<text x="([\d.]+)"(?=[^>]*>0\.\.1</text>)', lambda m: f'<text x="{float(m[1]) + by:.1f}"',
                      path.read_text(encoding="utf-8"))
    assert n, f"no label 0..1 in {path}"
    path.write_text(text, encoding="utf-8")


# ── lesson 1 ──

@figure
def chen_payment(folder):
    c = erdsvg.Chen(1700, 780, size=30)
    c.entity("p", 850, 390, "PAYMENT", w=380, h=150)
    for i, (x, y, name) in enumerate([(320, 180, "payment_id"), (850, 110, "amount_minor"), (1390, 180, "currency"),
                                      (320, 600, "state"), (850, 670, "created_at"), (1390, 600, "updated_at")]):
        c.attr(f"a{i}", x, y, name, of="p", key=not i)
    c.legend(40, 700, size=24, gap=36, rows=["rect", "key"])
    c.save(folder / "chen-payment.svg")


@figure
def erd_1(folder):
    names = ("payment_id", "amount_minor", "currency", "state", "created_at", "updated_at")
    d = erd(1100, 520, 34)
    d.entity("payment", 60, 20, 980, "payment", cols("payment", *names))
    order = ["payment", "payment.payment_id", ("payment.amount_minor", "payment.currency"), "payment.state",
             ("payment.created_at", "payment.updated_at")]
    d.save(folder / "erd-1.svg", order=order)


# ── lesson 2 ──

@figure
def split(folder):
    f = Steps(1800, 560)
    f.add(R(100, 40, 1600, 130, GREEN_BG, GREEN), T(900, 120, "The PSP owes us $100.00", 40, INK, 700, "middle"))
    f.add(R(100, 250, 1546, 130, BLUE_BG, BLUE), T(873, 330, "We owe the shop $97.00", 40, INK, 700, "middle"))
    f.add(R(1652, 250, 48, 130, YELLOW_BG, "#F9AB00"), L(1676, 380, 1676, 440, MUTED),
          T(1700, 490, "Our fee: $3.00", 40, INK, 700, "end"))
    f.save(folder / "split.svg")


@figure
def chen_merchant(folder):
    c = erdsvg.Chen(1800, 760, size=32)
    c.entity("m", 900, 140, "MERCHANT", w=360, h=140)
    c.entity("p", 330, 600, "PAYMENT", w=360, h=140)
    c.entity("a", 1470, 600, "ACCOUNT", w=360, h=140)
    c.rel("gets", 330, 340, "RECEIVES", w=330, h=150)
    c.rel("has", 1470, 340, "HAS", w=260, h=150)
    c.link("m", "gets", "1", src="l", via=[(330, 140)], card_at=0.45)
    c.link("gets", "p", "N")
    c.link("m", "has", "1", src="r", via=[(1470, 140)], card_at=0.45)
    c.link("has", "a", "N")
    c.legend(740, 590, size=26, gap=46, rows=["rect", "dia"])
    c.save(folder / "chen-merchant.svg", order=["m", "p", "gets", "a", "has"])


@figure
def erd_2(folder):
    d = erd(1800, 800, 25, ("old", "new"))
    d.entity("merchant", 60, 230, 640, "merchant", cols("merchant"), since="new")
    d.entity("account", 1100, 20, 640, "account", cols("account"), since="new")
    was = ("payment_id", "amount_minor", "currency", "state", "created_at", "updated_at")
    d.entity("payment", 1100, d.below("account", gap=60), 640, "payment",
             cols("payment", "merchant_id", *was, stage={"merchant_id": "new"}), kind="ext")
    d.rel("merchant", "account", "1", "N", src="r:@merchant_id", dst="l:@merchant_id", via="elbow")
    d.rel("merchant", "payment", "", "N", src="r:@merchant_id", dst="l:@merchant_id", via="elbow")
    d.save(folder / "erd-2.svg", reveal="new", order=["merchant", "account", "payment.merchant_id"])


# ── lesson 3 ──

@figure
def silent_psp(folder):
    s = seqsvg.Seq(width=1700, row=78, size=28, head=84)
    s.part("shop", "Shop", "person")
    s.part("us", "Our service", "container")
    s.part("psp", "PSP", "ext")
    s.msg("shop", "us", "a lamp, $100.00")
    s.msg("us", "psp", "charge $100.00")
    s.note("psp", "psp", "charges the card", "green")
    s.note("us", "psp", "The answer never arrives.", "red")
    s.note("us", "us", "Charged, or not?", "amber")
    s.save(folder / "silent-psp.svg")


@figure
def state_payment(folder):
    m = statesvg.States(1800, 800, box=(330, 120), size=30, name="payment")
    m.state("created", 90, 340, "CREATED", "we wrote it down")
    m.state("captured", 960, 40, "CAPTURED", "charged", kind="final")
    m.state("declined", 960, 640, "DECLINED", "not charged", kind="bad")
    m.state("unknown", 610, 340, "UNKNOWN", "we are finding out", kind="warn")
    m.state("refunded", 1440, 40, "REFUNDED", "all of it went back", kind="final")
    m.start("created")
    m.go("created", "captured", "the PSP says yes", bend=-60)
    m.go("created", "declined", "the PSP says no", bend=60)
    m.go("created", "unknown", "silence")
    m.go("unknown", "captured", "it did land", bend=60)
    m.go("unknown", "declined", "it never landed", bend=-60)
    m.go("captured", "refunded")
    # a state and the way into it are one step
    m.save(folder / "state-payment.svg")
    path_ = folder / "state-payment.steps.json"
    path_.write_text(json.dumps([["s:created", "init"], ["s:captured", "t:0"], ["s:declined", "t:1"], ["s:unknown", "t:2"],
                                 ["t:3"], ["t:4"], ["s:refunded", "t:5"]]), encoding="utf-8")


@figure
def erd_3(folder):
    d = erd(1800, 760, 24, ("old", "new"))
    new = {c: "new" for c in ("decline_reason", "refunded_minor", "version")}
    d.entity("payment", 30, 90, 530, "payment", cols("payment", stage=new), kind="ext")
    d.entity("refund", 650, 90, 500, "refund", cols("refund"), since="new")
    d.entity("payment_attempt", 1240, 90, 530, "payment_attempt", cols("payment_attempt"), since="new")
    d.rel("payment", "refund", "1", "N", src="r:@payment_id", dst="l:@payment_id", via="elbow")
    y1, y2 = d.anchor("refund", "r:@refund_id")[1], d.anchor("payment_attempt", "l:@refund_id")[1]
    d.rel("refund", "payment_attempt", "1", "N", src="r:@refund_id", dst="l:@refund_id", via=[(1180, y1), (1180, y2)])
    over(d, "payment", "payment_attempt", "payment_id", 40, 1212)
    d.save(folder / "erd-3.svg", reveal="new",
           order=["payment_attempt", "refund", ("payment.refunded_minor", "payment.version"), "payment.decline_reason"])


@figure
def two_clerks(folder):
    s = seqsvg.Seq(width=1700, row=72, size=28, head=84)
    s.part("a", "Clerk A", "person")
    s.part("db", "screening 7: 1 seat is free", "db")
    s.part("b", "Clerk B", "person")
    s.msg("a", "db", "is a seat free?")
    s.ret("db", "a", "yes, 1")
    s.msg("b", "db", "is a seat free?")
    s.ret("db", "b", "yes, 1")
    s.msg("a", "db", "sell it")
    s.msg("b", "db", "sell it", hl=True)
    s.note("db", "db", "1 seat, 2 tickets", "red")
    s.save(folder / "two-clerks.svg")


# ── lesson 4 ──

@figure
def postings(folder):
    """The three accounts of the lamp, side by side: every envelope adds up to zero."""
    f = Steps(1800, 800)
    xs = {"PSP_CLEARING": 300, "MERCHANT_PAYABLE": 740, "FEE_REVENUE": 1180}
    head = [R(x, 20, 400, 90, SOFT, GREY) + mono(x + 200, 75, name, 32) for name, x in xs.items()]
    meaning = [T(x + 200, 150, text, 27, MUTED, 500, "middle")
               for x, text in zip(xs.values(), ("the PSP owes us", "we owe the shop", "we earned"))]
    f.add(*head, *meaning, T(1690, 75, "sum", 32, INK, 700, "middle"))

    def row(y, label, amounts, fill, stroke):
        cells = [R(x, y, 400, 100, fill, stroke) + mono(x + 200, y + 63, a, 42) for x, a in zip(xs.values(), amounts) if a]
        return [T(40, y + 63, label, 34, INK, 700), *cells]

    def zero(y):
        return R(1620, y, 140, 100, GREEN_BG, GREEN) + mono(1690, y + 63, "0", 42)

    f.add(*row(200, "Capture", ("+10000", "", ""), BLUE_BG, BLUE))
    f.add(*row(200, "", ("", "-9700", ""), BLUE_BG, BLUE))
    f.add(*row(200, "", ("", "", "-300"), BLUE_BG, BLUE), zero(200))
    f.add(*row(350, "Refund", ("-2000", "+2000", ""), YELLOW_BG, "#F9AB00"), zero(350))
    f.add(L(40, 500, 1760, 500, GREY, 2), *row(560, "Balance", ("8000", "-7700", "-300"), SOFT, INK), zero(560))
    f.save(folder / "postings.svg")


@figure
def erd_4(folder):
    d = erd(1800, 800, 25, ("old", "new"))
    d.entity("payment_attempt", 40, 40, 560, "payment_attempt", cols("payment_attempt", "attempt_ref", "payment_id", "kind", "state"), kind="ext")
    d.entity("account", 40, 480, 560, "account", cols("account"), kind="ext")
    d.entity("journal_txn", 1060, 40, 640, "journal_txn", cols("journal_txn"), since="new")
    d.entity("journal_entry", 1060, 460, 640, "journal_entry", cols("journal_entry"), since="new")
    d.rel("payment_attempt", "journal_txn", "1", "0..1", src="r:@attempt_ref", dst="l:@attempt_ref", via="elbow")
    joined(d, "journal_txn", "journal_entry", "txn_id", 1760, side="r")
    d.rel("account", "journal_entry", "1", "N", src="r:@account_id", dst="l:@account_id", via="elbow")
    d.save(folder / "erd-4.svg", reveal="new", order=["journal_txn", "journal_entry"])
    nudge(folder / "erd-4.svg", -9)


# ── lesson 5 ──

@figure
def at_commit(folder):
    """The sum of one envelope while its entries arrive: wrong on the way, right at the end."""
    f = Steps(1800, 700)
    steps = [(200, "BEGIN", None), (520, "+10000", "10000"), (840, "-9700", "300"), (1160, "-300", "0"), (1480, "COMMIT", None)]
    f.add(L(120, 168, 1720, 168, GREY, 5), T(40, 330, "sum", 32, MUTED, 700), *[
        R(x - 110, 130, 220, 76, SOFT, INK) + mono(x, 180, name, 32) for x, name, _ in (steps[0], steps[-1])])
    for x, name, total in steps[1:4]:
        ok = total == "0"
        f.add(R(x - 110, 130, 220, 76, BLUE_BG, BLUE) + mono(x, 180, name, 32),
              R(x - 90, 280, 180, 76, GREEN_BG if ok else RED_BG, GREEN if ok else RED) + mono(x, 330, total, 34))
    f.add(arrow(520, 520, 520, 380, RED, 4), T(520, 565, "Check after every row:", 32, INK, 700, "middle"),
          T(520, 610, "refuses a good capture", 32, RED, 700, "middle"))
    f.add(arrow(1480, 520, 1480, 230, GREEN, 4), T(1480, 565, "Check at the commit:", 32, INK, 700, "middle"),
          T(1480, 610, "sees the finished envelope", 32, "#188038", 700, "middle"))
    f.save(folder / "at-commit.svg")


# ── lesson 6 ──

@figure
def lost_answer(folder):
    s = seqsvg.Seq(width=1700, row=74, size=28, head=84)
    s.part("shop", "Shop", "person")
    s.part("us", "Our service", "container")
    s.part("psp", "PSP", "ext")
    s.msg("shop", "us", "a lamp, $100.00")
    s.msg("us", "psp", "charge $100.00")
    s.ret("psp", "us", "charged")
    s.note("shop", "us", "This time, our answer gets lost.", "red")
    s.msg("shop", "us", "a lamp, $100.00")
    s.msg("us", "psp", "charge $100.00", hl=True)
    s.save(folder / "lost-answer.svg")


@figure
def pollers(folder):
    """Two pollers and one list: the second skips what the first has locked."""
    f = Steps(1800, 760)
    xs = [250 + i * 220 for i in range(6)]
    row = [R(x, 300, 190, 130, WHITE, INK) + T(x + 95, 380, f"job {i + 1}", 34, INK, 700, "middle") for i, x in enumerate(xs)]
    f.add(T(900, 270, "waiting to be printed", 28, MUTED, 500, "middle"), *row)

    def tint(x, col):  # over the box and its label, so that no label is drawn twice
        return f'<rect x="{x}" y="300" width="190" height="130" rx="6" fill="{col}" fill-opacity="0.16" stroke="{col}" stroke-width="5"/>'

    lock = [tint(x, BLUE) for x in xs[:2]]
    f.add(R(280, 40, 320, 100, BLUE, BLUE), T(440, 103, "Printer A", 36, WHITE, 700, "middle"),
          arrow(345, 140, 345, 290, BLUE, 4), arrow(565, 140, 565, 290, BLUE, 4), *lock,
          T(455, 475, "locked by A", 28, BLUE, 700, "middle"))
    f.add(R(1160, 600, 320, 100, GREEN, GREEN), T(1320, 663, "Printer B", 36, WHITE, 700, "middle"),
          path([(1160, 650), (455, 650), (455, 500)], RED, 4, dash=True), T(800, 625, "locked: skip them", 30, RED, 700, "middle"))
    take = [tint(x, GREEN) for x in xs[2:4]]
    f.add(*take, path([(1320, 600), (1320, 540), (785, 540), (785, 440)], GREEN, 4),
          path([(1005, 540), (1005, 440)], GREEN, 4), T(1130, 520, "B takes these", 30, "#188038", 700, "start"))
    f.save(folder / "pollers.svg")


@figure
def late_commit(folder):
    s = seqsvg.Seq(width=1700, row=60, size=28, head=84)
    s.part("a", "Transaction A", "container")
    s.part("b", "Transaction B", "container")
    s.part("p", "Poller", "db")
    s.note("a", "a", "writes event 7", "blue")
    s.note("b", "b", "writes event 8 and commits", "blue")
    s.note("p", "p", "sends 8, remembers 8", "green")
    s.note("a", "a", "commits event 7", "blue")
    s.note("p", "p", "looks above 8: nothing", "amber")
    s.note("a", "p", "Event 7 is never sent.", "red")
    s.save(folder / "late-commit.svg")


@figure
def erd_6(folder):
    d = erd(1800, 800, 24, ("old", "new"))
    d.entity("merchant", 700, 40, 400, "merchant", cols("merchant", "merchant_id"), kind="ext")
    d.entity("payment_attempt", 700, 320, 400, "payment_attempt", cols("payment_attempt", "attempt_ref"), kind="ext")
    d.entity("payment", 700, 600, 400, "payment", cols("payment", "payment_id"), kind="ext")
    d.entity("idempotency_key", 30, 170, 550, "idempotency_key", cols("idempotency_key"), since="new")
    d.entity("outbox_event", 1220, 170, 550, "outbox_event", cols("outbox_event"), since="new")
    d.rel("merchant", "idempotency_key", "1", "N", src="l:@merchant_id", dst="r:@merchant_id", via="elbow")
    d.rel("payment_attempt", "idempotency_key", "1", "0..1", src="l:@attempt_ref", dst="r:@attempt_ref", via="elbow")
    d.rel("merchant", "outbox_event", "1", "N", src="r:@merchant_id", dst="l:@merchant_id", via="elbow")
    d.rel("payment", "outbox_event", "1", "N", src="r:@payment_id", dst="l:@payment_id", via="elbow")
    d.save(folder / "erd-6.svg", reveal="new", order=["idempotency_key", "outbox_event"])
    nudge(folder / "erd-6.svg", 9)


# ── lesson 7 ──

@figure
def erd_7(folder):
    d = erd(1700, 640, 26, ("old", "new"))
    d.entity("recon_break", 1000, 20, 640, "recon_break", cols("recon_break"), since="new")
    y = d.anchor("recon_break", "l:@attempt_ref")[1]
    d.entity("payment_attempt", 60, 0, 580, "payment_attempt", cols("payment_attempt", "attempt_ref", "processor", "state", "settled_at"), kind="ext")
    top = y - d.anchor("payment_attempt", "r:@attempt_ref")[1]  # both ends of the line at the same height
    d.entity("payment_attempt", 60, top, 580, "payment_attempt", cols("payment_attempt", "attempt_ref", "processor", "state", "settled_at"), kind="ext")
    d.keys.remove("payment_attempt")
    d.rel("payment_attempt", "recon_break", "", "", src="r:@attempt_ref", dst="l:@attempt_ref", dashed=True)
    d.save(folder / "erd-7.svg", reveal="new")


def _sale(d, x, y):
    """The five tables of a sale, from left to right, with their relations."""
    d.entity("merchant", x, y, 400, "merchant", cols("merchant"))
    d.entity("account", x, d.below("merchant", gap=110), 400, "account", cols("account"))
    d.entity("payment", x + 470, y, 400, "payment", cols("payment"))
    d.entity("refund", x + 940, y, 400, "refund", cols("refund"))
    d.entity("payment_attempt", x + 1420, y, 430, "payment_attempt", cols("payment_attempt"))
    d.rel("merchant", "payment", "1", "N", src="r:@merchant_id", dst="l:@merchant_id", via="elbow")
    d.rel("merchant", "account", "1", "N", src="b:0.5", dst="t:0.5")
    d.rel("payment", "refund", "1", "N", src="r:@payment_id", dst="l:@payment_id", via="elbow")
    y1, y2 = d.anchor("refund", "r:@refund_id")[1], d.anchor("payment_attempt", "l:@refund_id")[1]
    d.rel("refund", "payment_attempt", "1", "N", src="r:@refund_id", dst="l:@refund_id", via=[(x + 1366, y1), (x + 1366, y2)])
    over(d, "payment", "payment_attempt", "payment_id", y - 45, x + 1388)


@figure
def erd_final_a(folder):
    d = erd(1880, 720, 23)
    _sale(d, 10, 70)
    d.save(folder / "erd-final-a.svg", order=["merchant", "account", "payment", "refund", "payment_attempt"])


@figure
def erd_final_b(folder):
    d = erd(1880, 720, 23)
    d.entity("journal_txn", 10, 20, 400, "journal_txn", cols("journal_txn"))
    d.entity("journal_entry", 10, d.below("journal_txn", gap=110), 400, "journal_entry", cols("journal_entry"))
    d.entity("idempotency_key", 480, 20, 430, "idempotency_key", cols("idempotency_key"))
    d.entity("outbox_event", 980, 20, 420, "outbox_event", cols("outbox_event"))
    d.entity("recon_break", 1470, 20, 400, "recon_break", cols("recon_break"))
    d.rel("journal_txn", "journal_entry", "1", "N", src="b:0.5", dst="t:0.5")
    d.save(folder / "erd-final-b.svg", order=["journal_txn", "journal_entry", "idempotency_key", "outbox_event", "recon_break"])


@figure
def erd_final(folder):
    """All ten tables with every column, for the pages. A video slide has no room for it."""
    d = erd(1900, 1420, 22)
    _sale(d, 20, 70)
    y = 780
    d.entity("journal_entry", 20, y, 400, "journal_entry", cols("journal_entry"))
    d.entity("journal_txn", 20, d.below("journal_entry", gap=110), 400, "journal_txn", cols("journal_txn"))
    d.entity("outbox_event", 510, y, 420, "outbox_event", cols("outbox_event"))
    d.entity("idempotency_key", 990, y, 420, "idempotency_key", cols("idempotency_key"))
    d.entity("recon_break", 1470, y, 410, "recon_break", cols("recon_break"))
    d.rel("account", "journal_entry", "1", "N", src="b:0.5", dst="t:0.5")
    d.rel("journal_txn", "journal_entry", "1", "N", src="t:0.5", dst="b:0.5")
    d.rel("payment", "outbox_event", "1", "N", src="b:0.5", dst="t:0.429")
    (x1, y1), x2 = d.anchor("payment_attempt", "b:0.2"), d.anchor("idempotency_key", "t:0.5")[0]
    d.rel("payment_attempt", "idempotency_key", "1", "0..1", src="b:0.2", dst="t:0.5", via=[(x1, 700), (x2, 700)])
    d.rel("payment_attempt", "recon_break", "", "", src="b:0.56", dst="t:0.519", dashed=True)
    _, y3 = d.anchor("journal_txn", "r:@attempt_ref")
    x1, _ = d.anchor("payment_attempt", "b:0.08")
    d.rel("payment_attempt", "journal_txn", "1", "0..1", src="b:0.08", dst="r:@attempt_ref", via=[(x1, 655), (465, 655), (465, y3)])
    d.save(folder / "erd-final.svg", reveal="none")
    nudge(folder / "erd-final.svg", 9)


# ── what the pages show ──

ON_PAGES = ("map-all", "erd-1", "split", "chen-merchant", "erd-2", "state-payment", "erd-3", "postings", "erd-4", "at-commit",
            "erd-6", "erd-7", "erd-final")


def pages(folder):
    """The pages show some of the same diagrams, without the files that only the videos need."""
    folder = pathlib.Path(folder)
    folder.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        draw(tmp)
        for name in ON_PAGES:
            shutil.copy(pathlib.Path(tmp) / f"{name}.svg", folder)


def draw(folder):
    folder = pathlib.Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for f in FIGURES.values():
        f(folder)
