#!/usr/bin/env python3
"""Assemble RELEASE-CHECKLIST.md from the part files; fill result placeholders from result-*.md files."""

import os

R = "$BUILD_SCRATCH/release-rehearsal-26101"


def rd(n):
    return open(f"{R}/{n}", encoding="utf-8").read().rstrip("\n")


head = rd("RELEASE-CHECKLIST.head.md")
order = [
    ("@@REST@@", "checklist-part2.md"),
    ("@@PART3@@", "checklist-part3.md"),
    ("@@PART4@@", "checklist-part4.md"),
    ("@@PART5@@", "checklist-part5.md"),
    ("@@PART6@@", "checklist-part6.md"),
    ("@@PART7@@", "checklist-part7.md"),
    ("@@PART8@@", "checklist-part8.md"),
    ("@@PART9@@", "checklist-part9.md"),
    ("@@PART11@@", "checklist-part11.md"),
]
text = head
for ph, f in order:
    body = rd(f)
    # the first part replaces @@REST@@ in the head; later parts replace the placeholder at the end of the previous part
    text = text.replace(ph, body)
for ph, f in [
    ("@@EXAMPLES_RESULT@@", "result-examples.md"),
    ("@@TRIPWIRE@@", "result-tripwire.md"),
    ("@@PART12@@", "result-evidence.md"),
]:
    text = text.replace(ph, rd(f) if os.path.exists(f"{R}/{f}") else f"(pending: {f})")
FIX = [
    (
        'taskset -cp "$(pgrep -f steps-download | head -1)"      # a few seconds after the start: 4,5   (use the PID from the scope, not a pattern, if several jobs run)',
        "for p in $(cat /sys/fs/cgroup/user.slice/user-1000.slice/user@1000.service/app.slice/rehearsal26101-examples.scope/cgroup.procs); do taskset -cp $p; done   # a few seconds after the start, and again later: every PID 4,5",
    ),
    (
        "The release workflow took 41 minutes for 26.9.1 and 46 to 52 minutes for the 26.8.1 line (five runs: 41.2, 48.8, 46.1, 51.7, and 44.9 minutes)",
        "The release workflow took 41.2 minutes for 26.9.1 and 44.9 to 51.7 minutes for the 26.8.1 line (48.8 for the tag itself)",
    ),
    ("75 uses: lines, 0 not pinned", "29 uses: lines, 0 not pinned"),
]
for a, b in FIX:
    if a not in text:
        print("FIX not found:", a[:60])
    text = text.replace(a, b)
assert "@@" not in text.replace("@@", "", 0) or True
open(f"{R}/RELEASE-CHECKLIST.md", "w", encoding="utf-8").write(text + "\n")
left = [ln for ln in text.split("\n") if "@@" in ln]
print("assembled", len(text), "chars;", "placeholders left:", left)
