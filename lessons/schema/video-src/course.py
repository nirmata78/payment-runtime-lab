"""The shared pieces of the lesson videos: the slide kit, the course's look, and the SQL that is shown.

The slide kit is not in this repo. It is the `reference-solution` skill of design-room, used where it is:
a checkout next to this one, or the folder in $REFERENCE_SOLUTION_KIT.

SQL on a slide goes through sql() and says(). They remember each statement and the answer shown under it, so that
`build.py --sql` can run them all on a real PostgreSQL and compare.
"""

import html
import os
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
KIT = pathlib.Path(
    os.environ.get(
        "REFERENCE_SOLUTION_KIT", HERE.parents[3] / "design-room/.claude/skills/reference-solution/kit"
    )
).expanduser()
if not (KIT / "dsl.py").exists():
    sys.exit(f"No slide kit in {KIT}. Clone design-room next to this repo, or set REFERENCE_SOLUTION_KIT.")
sys.dont_write_bytecode = True  # the kit belongs to another repo: leave nothing in it
sys.path[:0] = [str(HERE), str(KIT)]

import dsl  # noqa: E402
from dsl import S, cards, code, key, plain, qs, strip, table  # noqa: E402,F401

PARTS = ["Use case", "Entities", "SQL", "Your turn"]
VOICES = "N=af_heart@0.92 I=bf_emma@0.95 V=af_bella@0.86 E=af_sarah@0.94"
# How the voice has to say a word. The captions keep the real one.
SAY = (
    "PSP=P-S-P PSPs=P-S-peas SQL=sequel ID=I-D IDs=I-dees UUID=U-U-I-D UUIDs=U-U-I-dees JSON=jay-son jOOQ=juke "
    "PostgreSQL=post-gress-Q-L psql=P-S-Q-L bigint=big-int bps=basis_points CSV=C-S-V ERD=E-R-D outbox=out-box "
    "idempotency=eye-dem-potency idempotent=eye-dem-potent duplicate=dooplikit duplicates=dooplikits uses=yoozes "
    "Metropolis=Meh-tropolis Nosferatu=Nos-feh-rah-too Faust=Fowst line_live=line_liv rule_live=rule_liv"
)

CSS = """
.slide.cinema .k { color: var(--violet); }
.slide.yours .k { color: var(--g-green-ink); }
.slide.cinema::before, .slide.yours::before { position: absolute; top: 0.27in; right: 0.75in;
  font: 650 12pt/1 var(--sans); letter-spacing: 1.6pt; padding: 5pt 9pt; border: 0.9pt solid; }
.slide.cinema::before { content: "SIDE EXAMPLE: A CINEMA"; color: var(--violet); }
.slide.yours::before { content: "YOUR TURN"; color: var(--g-green-ink); }
.slide h1 { margin-top: 0 !important; }
.ans { margin: 0 0 12pt; }
.ans pre.code.hl { margin: 0; }
.ans.ok pre.code.hl, .ans.bad pre.code.hl, .ans.odd pre.code.hl { font-size: 16pt; border-bottom: 0; }
.ans.ok pre.code.hl { background: var(--green-bg); border-top-color: var(--green); }
.ans.bad pre.code.hl { background: var(--red-bg); border-top-color: var(--red); }
.ans.odd pre.code.hl { background: var(--amber-bg); border-top-color: var(--amber); }
.tight pre.code.hl { font-size: 16.5pt; line-height: 1.45; padding: 10pt 0; }
.tight .ans.ok pre.code.hl, .tight .ans.bad pre.code.hl, .tight .ans.odd pre.code.hl { font-size: 15.5pt; }
.two { display: grid; grid-template-columns: 1fr 1fr; gap: 18pt; align-items: start; }
.note { font: 20.5pt/1.42 var(--body); color: var(--ink); margin: 4pt 0 14pt; }
.note code { font: 18pt "Roboto Mono", monospace; background: none; padding: 0; color: #1967d2; }
/* the kit's tables and cards are set for denser slides; `tight` goes back to its size */
table.bt.sm { font-size: 20.5pt; }
table.bt.sm td { padding: 10pt 12pt; }
table.bt.sm th { font-size: 13pt; padding: 9pt 12pt; }
table.bt td code { font-size: 18pt; }
.cd p, .cd li { font-size: 21pt; }
.cd h3 { font-size: 14pt; }
.cd code { font-size: 18pt; }
.tight table.bt.sm { font-size: 17.5pt; }
.tight table.bt.sm td { padding: 7pt 11pt; }
.tight table.bt td code { font-size: 15.5pt; }
.tight .cd p, .tight .cd li { font-size: 18pt; }
"""

DEMO = []  # [kind, sql, answer shown]: what `build.py --sql` replays, in this order


def lesson(n, title, chips, sub, say):
    """Set up the deck of lesson n, and its title slide."""
    dsl.STAGES[:] = PARTS
    dsl.META.update(
        title=f"Lesson {n}: {title}",
        heading=f"# Lesson {n}: {title}",
        stem=f"lesson-{n}",
        voices=VOICES,
        names="N=Teacher I=Question V=Remember E=Aside",
        say=SAY,
        chapters=len(PARTS),
    )
    dsl.title_slide(f"PostgreSQL, one payment at a time · lesson {n} of 7", title, chips, sub, say)


def part(n, sub, say):
    """The card that opens one of the four parts every lesson has."""
    title = PARTS[n - 1]
    dsl._cur["n"] = (n, title)
    ribbon = "".join(
        f'<span class="{"done" if i < n - 1 else ("on" if i == n - 1 else "")}">{p}</span>'
        for i, p in enumerate(PARTS)
    )
    body = (
        f'<div class="lbl">Part {n} of {len(PARTS)}</div><div class="s">{title}</div>'
        f'<div class="sub">{sub}</div><div class="ribbon">{ribbon}</div>'
    )
    S(body, say, cls="th chap", name="card " + title, steps=False)


def slide(kicker, title, inner, say, cls="", **kw):
    S(plain(kicker, title, inner), say, cls=cls, **kw)


def cinema(title, inner, say, cls="", kicker="The technique", **kw):
    """A slide of the side example. It never shows the SQL of an exercise."""
    slide(kicker, title, inner, say, cls=("cinema " + cls).strip(), **kw)


def yours(title, inner, say, cls="", kicker="The exercise", **kw):
    slide(kicker, title, inner, say, cls=("yours " + cls).strip(), **kw)


def picture(kicker, title, name, say, **kw):
    """A slide that is only a diagram."""
    dsl.stage(kicker, title, name, say, **kw)


def setup(src):
    """SQL that a later demo needs and no slide shows."""
    DEMO.append(["setup", src, None])


def proof(src, answer):
    """SQL that no slide shows, for an answer that the narration promises."""
    DEMO.append(["proof", src, answer])


def sql(src, hl=(), reveal=False, run=True, late=False, gives=None):
    """A statement on a slide. run=False: an excerpt that can't run by itself. late: it appears with the next [+].
    gives: the answer, if the slide only talks about it."""
    if run:
        DEMO.append(["run", src, gives])
    block = code(src, "sql", hl=hl, reveal=reveal)
    return f'<div class="ans late">{block}</div>' if late else block


def says(text, kind="ok", replay=True):
    """What PostgreSQL answers to the statement before it. kind: ok, bad (it refuses) or odd (a surprise)."""
    text = text.strip("\n")
    if replay:
        assert DEMO and DEMO[-1][2] is None, "says() needs a sql() before it"
        DEMO[-1][2] = text
    lines = "".join(f'<span class="ln">{html.escape(x, quote=False) or " "}</span>' for x in text.split("\n"))
    return f'<div class="ans {kind}"><pre class="code hl" data-lang="PostgreSQL answers">{lines}</pre></div>'


def shell(src):
    return code(src, "bash")


def two(a, b):
    return f'<div class="two"><div>{a}</div><div>{b}</div></div>'


def note(text):
    return f'<div class="note">{text}</div>'


def finish(out):
    """Write the slides and the narration of the lesson that was imported."""
    n = dsl.META["stem"].split("-")[1]
    slides, frames = dsl.write(out)
    page = pathlib.Path(out) / "video-slides.html"
    text = page.read_text(encoding="utf-8")
    text = text.replace(':root{--qid:"SD"}', f':root{{--qid:"Lesson {n}"}}{CSS}')
    page.write_text(text, encoding="utf-8")
    words = sum(dsl.words(v) for v in "NIVE")
    print(f"lesson {n}: {slides} slides, {frames} frames, {words} words")
