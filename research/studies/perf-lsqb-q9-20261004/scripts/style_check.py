#!/usr/bin/env python3
"""style_check.py FILE...: first line 'Title: ', no em or en dashes, no private paths, prose paragraphs on one line
(outside code blocks no two adjacent non-empty lines unless list items, headings, or table rows), and a list of
'X, Y and Z' candidates (missing serial comma) to read by hand."""
import re
import sys

bad = 0
for p in sys.argv[1:]:
    t = open(p, encoding="utf-8").read()
    lines = t.split("\n")
    probs = []
    if not lines[0].startswith("Title: "):
        probs.append("first line is not 'Title: '")
    if ", " in t or "–" in t:
        probs.append("em or en dash present")
    for pat in ("/home/", "~/", "hunt-work", ".notes", "/tmp/", "tk@", "mini"):
        if pat in t:
            probs.append(f"private path or host marker: {pat!r}")
    inside = False
    prev = ""
    for i, l in enumerate(lines[1:], 2):
        if l.startswith("```"):
            inside = not inside
            prev = ""
            continue
        if inside:
            continue
        structural = lambda s: s.startswith(("- ", "#", "|", "1. ", "2. ", "3. ", "4. "))  # noqa: E731
        if l.strip() and prev.strip() and not (structural(l) and structural(prev)):
            probs.append(f"line {i}: hard wrap? {l[:60]!r}")
        prev = l
    for m in re.finditer(r"(?<![`\w])(\w[\w`'\"]*), ([\w`'\"][^,.;:]{0,40}?) (and|or) ", re.sub(r"```.*?```", "", t, flags=re.S)):
        pass
    cands = re.findall(r"[^,.;:\n]{0,60}, [^,.;:\n]{1,40}, [^,.;:\n]{1,40}[^,] (?:and|or) [^,.;:\n]{1,30}", re.sub(r"```.*?```", "", t, flags=re.S))
    print(f"== {p}: {'OK' if not probs else 'PROBLEMS'}")
    for x in probs:
        print("  " + x)
    for c in cands:
        print("  serial-comma candidate: " + c.strip()[:140])
    bad += bool(probs)
sys.exit(1 if bad else 0)
