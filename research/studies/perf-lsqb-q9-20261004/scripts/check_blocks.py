#!/usr/bin/env python3
"""check_blocks.py DRAFT.md JAVA_FILE [OUT_FILE ...]: the draft's ```java block must be byte-identical to JAVA_FILE;
each later ``` block (without a language) must be byte-identical to the given output file with its trailing "rc=..." line
removed (pass '-' to skip a block)."""
import re
import sys

draft = open(sys.argv[1], encoding="utf-8").read()
blocks = re.findall(r"^```(\w*)\n(.*?)^```$", draft, re.M | re.S)
ok = True
java = [b for lang, b in blocks if lang == "java"]
src = open(sys.argv[2], encoding="utf-8").read()
if len(java) != 1 or java[0] != src:
    ok = False
    print(f"JAVA BLOCK DIFFERS from {sys.argv[2]} ({len(java)} java blocks)")
else:
    print(f"java block == {sys.argv[2]} ({len(src.encode())} bytes)")
plain = [b for lang, b in blocks if lang == ""]
for i, path in enumerate(sys.argv[3:]):
    if path == "-":
        continue
    out = open(path, encoding="utf-8").read()
    out = re.sub(r"^rc=.*\n?", "", out, flags=re.M)
    if i >= len(plain):
        ok = False
        print(f"missing output block {i} for {path}")
    elif plain[i] != out:
        ok = False
        print(f"OUTPUT BLOCK {i} DIFFERS from {path}")
        import difflib
        print("".join(list(difflib.unified_diff(out.splitlines(True), plain[i].splitlines(True), "file", "draft"))[:30]))
    else:
        print(f"output block {i} == {path}")
sys.exit(0 if ok else 1)
