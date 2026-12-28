#!/usr/bin/env python3
"""Check what mkdocs can't: the documentation index and the pull request's Docs line.

python3 scripts/check_docs.py            check DOCUMENTATION.md against the repo
python3 scripts/check_docs.py --pr-body  check the pull request description in $PR_BODY
"""

import os
import re
import subprocess
import sys
from pathlib import Path

INDEX = "DOCUMENTATION.md"
TIERS = {"intent", "derived", "generated"}
# CLAUDE.md only imports AGENTS.md; .github holds templates.
NOT_PAGES = {INDEX, "CLAUDE.md"}
ENTRY = re.compile(r"^- \[[^\]]+\]\(([^)#\s]+)(?:#[^)]*)?\)(?: `([^`]*)`)?")
DOCS_LINE = re.compile(r"^Docs:[ \t]*(\S.*)$", re.MULTILINE)


def index_errors(index: str, pages: set[str]) -> list[str]:
    """Compare the index text with the repo's Markdown pages."""
    errors, listed = [], set()
    for number, line in enumerate(index.splitlines(), 1):
        if not line.startswith("- "):
            continue
        entry = ENTRY.match(line)
        if not entry:
            errors.append(f"{INDEX}:{number}: expected '- [Title](path) `tier` — summary'")
            continue
        path, tier = entry.groups()
        if path in listed:
            errors.append(f"{INDEX}:{number}: {path} is listed twice")
        listed.add(path)
        if path not in pages:
            errors.append(f"{INDEX}:{number}: {path} is not a page in this repo")
        if tier not in TIERS:
            errors.append(f"{INDEX}:{number}: {path} needs a tier: {', '.join(sorted(TIERS))}")
    errors += [f"{INDEX}: {page} is not listed" for page in sorted(pages - listed)]
    return errors


def pr_body_errors(body: str) -> list[str]:
    """Require a filled-in Docs line; 'no impact' is a valid answer."""
    text = re.sub(r"<!--.*?-->", "", body.replace("\r\n", "\n"), flags=re.DOTALL)
    if DOCS_LINE.search(text):
        return []
    return [
        "The pull request description has no filled-in 'Docs:' line. Run /pragmatic-codewiki:doc-sync, "
        "then write what it updated, or 'no impact' and why."
    ]


def repo_pages(root: Path) -> set[str]:
    """Markdown files that are tracked, or new and not ignored."""
    output = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "*.md"],
        cwd=root, check=True, capture_output=True, text=True,
    ).stdout
    return {
        page for page in output.split("\0")
        if page and page not in NOT_PAGES and not page.startswith(".github/") and (root / page).is_file()
    }


def main() -> int:
    if sys.argv[1:] == ["--pr-body"]:
        errors = pr_body_errors(os.environ.get("PR_BODY", ""))
    elif not sys.argv[1:]:
        root = Path(__file__).resolve().parent.parent
        errors = index_errors((root / INDEX).read_text(encoding="utf-8"), repo_pages(root))
    else:
        print(__doc__, file=sys.stderr)
        return 2
    for error in errors:
        print(error, file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
