#!/usr/bin/env python3
"""trace_numbers.py: every number in the prose of drafts/final-upstream-{A,B,C}.md (outside code blocks and link
targets), with the saved outputs under out/rerun-0bb737d458 that contain it verbatim (thousands separators removed),
the repro source that defines it, or 'COMPUTED' when it is a ratio the generator printed (make_final_A.py)."""
import re
from pathlib import Path

D = Path(__file__).resolve().parent.parent
O = D / "out/rerun-0bb737d458"
outs = {p.name: p.read_text(encoding="utf-8", errors="replace") for p in sorted(O.glob("*.txt"))}
srcs = {p.name: p.read_text(encoding="utf-8") for p in (D / "AntiJoinRepro.java", D / "WhereTwice.java", D / "MatchNotRepro.java")}
for x in "ABC":
    t = (D / f"drafts/final-upstream-{x}.md").read_text(encoding="utf-8")
    prose = re.sub(r"^```.*?^```$", "", t, flags=re.M | re.S)
    prose = re.sub(r"\]\([^)]*\)", "]", prose)          # link targets
    prose = re.sub(r"\[[^\]]*lines? [\d-]+\]", "", prose)  # link texts that name line numbers
    prose = re.sub(r"#\d{3,5}", "", prose)               # issue numbers
    prose = re.sub(r"`[0-9a-f]{9,40}`", "", prose)       # SHAs
    prose = re.sub(r"\b(26\.10\.1|26\.9\.1|25\.0\.4|21\.0\.12|2026-\d\d-\d\d)\b", "", prose)
    print(f"== final-upstream-{x}.md")
    seen = set()
    for m in re.finditer(r"(?<![\w.])(\d[\d,]*(?:\.\d+)?)(%|x)?", prose):
        tok = m.group(1).rstrip(",")
        key = tok + (m.group(2) or "")
        if key in seen:
            continue
        seen.add(key)
        bare = tok.replace(",", "")
        hits = [n for n, s in outs.items() if re.search(rf"(?<![\d.]){re.escape(bare)}(?![\d])", s.replace(",", ""))]
        shits = [n for n, s in srcs.items() if re.search(rf"(?<![\d.]){re.escape(bare)}(?![\d])", s.replace("_", "").replace(",", ""))]
        where = ", ".join(hits[:4]) + (" ..." if len(hits) > 4 else "") if hits else ("source " + ", ".join(shits) if shits else "UNTRACED")
        print(f"  {key:>12}  {where}")
