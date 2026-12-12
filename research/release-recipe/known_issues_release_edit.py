#!/usr/bin/env python3
"""Release edit for docs/guide/known-issues.md: entries leave the page when the release
that fixes them ships (the page's own rule).  Run from the repository root.

Removes every `## ` entry that says **Fixed in 26.10.1**; keeps the rest.  Prints what it did.
Usage: known_issues_release_edit.py ["+<heading prefix to remove although not marked fixed>"] [<heading prefix to keep>]
The release rehearsal used: known_issues_release_edit.py "+A SQL decimal literal keeps only the digits a double holds" (fixed by upstream PR #8877, in the release; verified on the official wheel)
"""

import re
import sys

PATH = "bindings/python/docs/guide/known-issues.md"
FIXED = "**Fixed in 26.10.1**"
KEEP_EXTRA = {a for a in sys.argv[1:] if not a.startswith("+")}  # headings (prefix match) to keep even if marked fixed
FORCE_REMOVE = {
    a[1:] for a in sys.argv[1:] if a.startswith("+")
}  # headings (prefix match) to remove although not marked fixed

s = open(PATH, encoding="utf-8").read()
head, *entries = re.split(r"(?m)^(?=## )", s)
kept, removed = [], []
for e in entries:
    title = e.split("\n", 1)[0][3:]
    if (FIXED in e and not any(title.startswith(k) for k in KEEP_EXTRA)) or any(
        title.startswith(k) for k in FORCE_REMOVE
    ):
        removed.append(title)
    else:
        kept.append(e)
OLD_LINE = "The last entry is not an engine bug: it is a\nrace in JPype,"
NEW_LINE = "The entry about Ctrl-C is not an engine bug: it is a\nrace in JPype,"
assert head.count(OLD_LINE) == 1, "intro sentence not found"
head = head.replace(OLD_LINE, NEW_LINE)
body = head + "".join(kept)
# the kept entries were measured on snapshots; the official 26.10.1 jars are the same build (d36b4ca3ae), and the strict
# tripwire tests of these entries fail as expected on the official wheel (rehearsal 2026-10-06)
WORDING = [
    (
        "measured through the bindings on\na 26.10.1 snapshot of upstream d36b4ca3ae, and in Java on that build,",
        "measured through the bindings on\n26.10.1 (the official jars are upstream build d36b4ca3ae), and in Java on that build,",
    ),
    (
        "measured through the\nbindings on a 26.10.1 snapshot of upstream d36b4ca3ae, and in Java on that build,",
        "measured through the\nbindings on 26.10.1 (the official jars are upstream build d36b4ca3ae), and in Java on that build,",
    ),
    (
        "From the snapshot that carries\n  upstream #9271, `id(p1) <> id(p3)`",
        "In 26.10.1, which carries\n  upstream #9271, `id(p1) <> id(p3)`",
    ),
]
for old, new in WORDING:
    if body.count(old) == 1:
        body = body.replace(old, new)
    else:
        print("wording not applied (entry removed or text changed):", old[:60].replace("\n", " "))
open(PATH, "w", encoding="utf-8").write(body)
print(f"removed {len(removed)}, kept {len(kept)}")
for t in removed:
    print("  - " + t)
for e in kept:
    print("  + " + e.split("\n", 1)[0][3:])
