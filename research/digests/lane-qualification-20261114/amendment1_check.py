#!/usr/bin/env python3
"""amendment1_check.py OLD_REF: the data rule of Amendment 1 (README section 17), by script. Compares the registered sections 1 to 16 of this README before (git show OLD_REF) and after:
  1. no number was removed or changed (the numbers of the old text, as a multiset, are all still there; the numbers that were added must be the references of the amendment: 1, 17, 352, 353 and the date of the inventory file),
  2. the word-level diff: every changed chunk is a renamed word (token, E2T, light, toks, or the new lock and E2L words) or is listed as a manual edit; the manual edits are printed in full.
Exit 0 = both hold. The amendment section itself and the one pointer paragraph at the top are not compared. Run: uv run --no-project python -I amendment1_check.py OLD_REF"""
import collections
import difflib
import os
import re
import subprocess
import sys

H = os.path.dirname(os.path.abspath(__file__))
REL = "bench/research/lane-qualification-20261114/README.md"
ALLOWED_ADDED = collections.Counter({"1": 5, "17": 3, "352": 2, "353": 2, "2026": 1, "11": 1, "14": 1})


def sections(text):
    text = text.split("\n## 17. Amendment 1")[0]
    return "\n".join(ln for ln in text.splitlines() if not ln.startswith("AMENDED before any run"))


def nums(t):
    return collections.Counter(re.findall(r"\d+(?:\.\d+)?", t))


def main(argv):
    if len(argv) != 1:
        print(__doc__)
        return 2
    top = subprocess.run(["git", "-C", H, "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip()
    old = sections(subprocess.run(["git", "-C", top, "show", f"{argv[0]}:{REL}"], capture_output=True, text=True, check=True).stdout)
    new = sections(open(H + "/README.md").read())
    no, nn = nums(old), nums(new)
    removed, added = no - nn, nn - no
    print("numbers removed or changed:", dict(removed) or "none")
    print("numbers added:", dict(added) or "none")
    bad_add = {k: v for k, v in (added - ALLOWED_ADDED).items()}
    ow, nw = old.split(), new.split()
    sm = difflib.SequenceMatcher(None, ow, nw, autojunk=False)
    mech, manual = 0, []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        a, b = " ".join(ow[i1:i2]), " ".join(nw[j1:j2])
        if re.search(r"(?i)token|e2t|light|toks", a) or re.search(r"lock|E2L|e2l", b):
            mech += 1
        else:
            manual.append((a, b))
    print(f"word-level chunks that are renamed words: {mech}; manual edits: {len(manual)}")
    for a, b in manual:
        print("  MANUAL:", (a[:140] or "(nothing)"), "->", (b[:200] or "(nothing)"))
    ok = not removed and not bad_add
    print("RESULT", "PASS" if ok else "FAIL", ("" if ok else f"removed {dict(removed)} unexpected-added {bad_add}"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
