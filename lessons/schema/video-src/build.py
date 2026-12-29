#!/usr/bin/env python3
"""Build the lesson videos.

python3 build.py 1 3          make videos/lesson-1.mp4 and lesson-3.mp4, with captions beside them; no number: all seven
python3 build.py --draft 1    check the layout only, and write a picture of every slide to build/lesson-1/shots
python3 build.py --sql 1      run the SQL of the slides, and compare PostgreSQL's answers with the ones on the slides
python3 build.py --pages      write the diagrams that the lesson pages show to diagrams/
"""

import argparse
import importlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
import course  # noqa: E402
import figures  # noqa: E402
import paths  # noqa: E402  (the kit's own: where its Python environments are)

VIDEOS = HERE.parent / "videos"
BUILD = HERE / "build"
CONTAINER = os.environ.get("PRACTICE_CONTAINER", "schema-practice-postgres-1")


def deck(n):
    """Write the diagrams, slides and narration of lesson n. Runs in its own process: the kit keeps one deck in memory."""
    out = BUILD / f"lesson-{n}"
    out.mkdir(parents=True, exist_ok=True)
    figures.draw(out / "svg")
    course.dsl.META["svg"] = str(out / "svg")
    importlib.import_module(f"lesson{n}")
    course.finish(out)


def layout(n):
    """Measure every slide in a browser: text that overflows, overlaps or is too small stops the build."""
    out = BUILD / f"lesson-{n}"
    shots = out / "shots"
    shutil.rmtree(shots, ignore_errors=True)
    slides = len(set(re.findall(r'data-n="(\d+)"', (out / "video-slides.html").read_text(encoding="utf-8"))))
    return subprocess.run(
        [paths.PY, course.KIT / "check_layout.py", "--html", out / "video-slides.html", "--svg-dir", out / "svg",
         "--css-dir", course.KIT, "--shots", shots, "--only", ",".join(map(str, range(slides)))],
        env=os.environ | {"PYTHONDONTWRITEBYTECODE": "1"},
    ).returncode


def videos(lessons):
    """Slides to frames, narration to speech, and both to an MP4."""
    jobs = []
    for n in lessons:
        out = BUILD / f"lesson-{n}"
        shutil.rmtree(out / "frames", ignore_errors=True)
        subprocess.run(
            [paths.PY, course.KIT / "render_slides.py", "--html", out / "video-slides.html", "--prefix", "v",
             "--svg-dir", out / "svg", "--css-dir", course.KIT, "--out", out / "frames"],
            check=True, stdout=subprocess.DEVNULL, env=os.environ | {"PYTHONDONTWRITEBYTECODE": "1"},
        )
        jobs.append({"id": f"lesson-{n}", "script": str(out / f"lesson-{n}.script.md"), "frames": str(out / "frames"),
                     "out": str(VIDEOS / f"lesson-{n}.mp4"), "log": str(out / "video.log")})
    VIDEOS.mkdir(exist_ok=True)
    (BUILD / "jobs.json").write_text(json.dumps(jobs), encoding="utf-8")
    subprocess.run([paths.kokoro_python(), course.KIT / "media_pool.py", BUILD / "jobs.json", BUILD / "result.json"],
                   check=True, env=os.environ | {"PYTHONDONTWRITEBYTECODE": "1"})
    result = json.loads((BUILD / "result.json").read_text(encoding="utf-8"))
    return [f"{k}: {v}" for k, v in result.items() if v["status"] != "ok"]


def flat(text):
    """psql's output without its line numbers, borders and line breaks."""
    text = re.sub(r"psql:<stdin>:\d+: ", "", text)
    text = re.sub(r"^[-+ ]*-[-+ ]*$", "", text, flags=re.MULTILINE)
    return re.sub(r"[\s|]+", " ", text).strip()


def replay(n):
    """Run the SQL of lesson n in a new database, in one session. "…" on a slide stands for anything."""
    course.dsl.META["svg"] = str(BUILD / f"lesson-{n}" / "svg")
    importlib.import_module(f"lesson{n}")
    psql = "psql -X -U postgres -d %s 2>&1"
    script = "".join(f"\\echo @@{i}\n{src}\n" for i, (_, src, _) in enumerate(course.DEMO))
    run = lambda db, sql: subprocess.run(  # noqa: E731
        ["docker", "exec", "-i", CONTAINER, "sh", "-c", psql % db], input=sql, text=True, capture_output=True, check=True
    ).stdout
    db = f"slides_{os.getpid()}"  # a name of its own, so that it can't meet a database of yours
    run("postgres", f"CREATE DATABASE {db};")
    try:
        got = re.split(r"^@@\d+\n", run(db, script), flags=re.MULTILINE)[1:]
    finally:
        run("postgres", f"DROP DATABASE {db};")
    wrong = 0
    for (kind, src, shown), real in zip(course.DEMO, got, strict=True):
        at, missing = 0, None
        for piece in [flat(p) for p in (shown or "").split("…")]:
            found = flat(real).find(piece, at)
            if found < 0:
                missing = piece
                break
            at = found + len(piece)
        surprise = "ERROR:" in real and (shown is None or "ERROR:" not in shown)
        if missing is not None or surprise:
            wrong += 1
            print(f"lesson {n}, {kind}:\n{src}\nshown: {shown}\nreal:  {real}")
    print(f"lesson {n}: {len(got)} statements run, {sum(1 for d in course.DEMO if d[2])} answers compared, {wrong} wrong")
    return wrong


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("lessons", nargs="*", type=int, default=[])
    what = ap.add_mutually_exclusive_group()
    for flag in ("draft", "sql", "pages", "deck"):
        what.add_argument(f"--{flag}", action="store_true")
    a = ap.parse_args()
    lessons = a.lessons or [n for n in range(1, 8) if (HERE / f"lesson{n}.py").exists()]
    if a.pages:
        return figures.pages(HERE.parent / "diagrams")
    if a.deck:
        return deck(lessons[0])
    if a.sql and len(lessons) == 1:
        return replay(lessons[0]) > 0
    # one process per lesson from here on
    again = [sys.executable, __file__]
    if a.sql:
        return max(subprocess.run([*again, "--sql", str(n)]).returncode for n in lessons)
    if any([subprocess.run([*again, "--deck", str(n)]).returncode for n in lessons]):
        return 1
    if a.draft:
        return max(layout(n) for n in lessons)
    failed = videos(lessons)
    print("\n".join(failed) or f"done: {VIDEOS}")
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())
