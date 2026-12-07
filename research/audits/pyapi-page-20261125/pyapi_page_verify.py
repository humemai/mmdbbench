"""Run every example of the page in order against the after wheels (both packages) in the fitness sandbox and compare the printed output with the page's output
blocks; also check that the page names nothing of the study (tables, tasks, data). Writes verify.json.
  uv run --no-project --python 3.12 python pyapi_page_verify.py
"""
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
FIT = os.path.join(os.path.dirname(HERE), "pyapi-fitness-20261125")
sys.path.insert(0, FIT)
import pyapi_p5store as S  # noqa: E402
import pyapi_sandbox as X  # noqa: E402

PAGE = os.path.join(HERE, "page", "sql-for-sql-users.adoc")
CELLS = ["arcadedb-after", "arcadedb-jvm-after"]
LOG_LINE = re.compile(r"^(\d{4}-\d{2}-\d{2} |WARNING: )")


def blocks(text):
    """[(python code, expected output or None)] in page order."""
    out = []
    for m in re.finditer(r"\[source,(python|text)\]\n----\n(.*?)\n----", text, re.S):
        if m.group(1) == "python":
            out.append([m.group(2), None])
        else:
            assert out and out[-1][1] is None, "an output block without a code block before it"
            out[-1][1] = m.group(2)
    return out


def study_words():
    words = {"Person", "Topic", "Memory", "Fact", "MENTIONS", "ABOUT_EDGE", "DESCRIBES", "SUPERSEDES", "importance", "created", "valid_from", "valid_to", "attribute", "detail", "role"}
    words |= {p for p, _ in S.PERSONS} | set(S.TOPICS) | {"event", "preference", "summary", "city", "employer", "diet", "Mira", "gardening", "inbox"}
    for chains in (S.CITY_CHAINS, S.EMPLOYER_CHAINS, S.DIET_CHAINS):
        words |= {v for vs in chains.values() for v in vs}
    for objects in S.OBJECTS.values():
        words |= {w for o in objects for w in o.split() if w[0].isupper() and len(w) > 2}
    return words - {"home", "work", "job", "books", "food", "music", "health", "travel"}, {"home", "work", "job", "books", "food", "music", "health", "travel"}


def main():
    text = open(PAGE, encoding="utf-8").read()
    bl = blocks(text)
    code = "".join(f"{c}\nprint('<<<END {i}>>>', flush=True)\n" for i, (c, _) in enumerate(bl))
    result = {"page_sha256": hashlib.sha256(text.encode()).hexdigest(), "chars": len(text), "lines": len(text.splitlines()), "code_blocks": len(bl),
              "output_blocks": sum(1 for _, o in bl if o is not None), "cells": {}}
    os.makedirs(X.WORK, exist_ok=True)
    ok = True
    for cell in CELLS:
        d = tempfile.mkdtemp(prefix="page-verify-", dir=X.WORK)
        open(os.path.join(d, "attempt.py"), "w").write(code)
        r = X.run_sandboxed(cell, d, ["attempt.py"])
        shutil.rmtree(d, ignore_errors=True)
        parts = re.split(r"<<<END (\d+)>>>\n", r["stdout"])
        got = {int(parts[i + 1]): "\n".join(x for x in parts[i].splitlines() if x.strip() and not LOG_LINE.match(x)) for i in range(0, len(parts) - 1, 2)}
        bad = [i for i, (_, exp) in enumerate(bl) if got.get(i) != (exp.strip() if exp else "")]
        result["cells"][cell] = {"exit": r["rc"], "blocks_matching": len(bl) - len(bad), "mismatch": {i: got.get(i) for i in bad}, "stderr_tail": r["stderr"][-600:] if r["rc"] else ""}
        ok = ok and r["rc"] == 0 and not bad
        print(cell, "exit", r["rc"], "blocks matching", len(bl) - len(bad), "of", len(bl), ("mismatch " + json.dumps(result["cells"][cell]["mismatch"])[:300]) if bad else "")
        if r["rc"]:
            print(r["stderr"][-800:])
    exact, common = study_words()
    hits = sorted(w for w in exact if re.search(rf"\b{re.escape(w)}\b", text, re.I))
    hits += sorted(w for w in common if re.search(rf"[\"']{w}[\"']", text))  # ordinary words: refused only as a quoted value
    result["study_words_found"] = hits
    ok = ok and not hits
    result["ok"] = ok
    json.dump(result, open(os.path.join(HERE, "verify.json"), "w"), indent=1)
    print(f"page {result['lines']} lines, {result['chars']} characters; study words found: {hits}; {'OK' if ok else 'FAILED'}")
    sys.stdout.flush()
    os._exit(0 if ok else 1)


if __name__ == "__main__":
    os.sched_setaffinity(0, {12, 13, 14, 15})
    os.nice(19 - os.nice(0))
    main()
