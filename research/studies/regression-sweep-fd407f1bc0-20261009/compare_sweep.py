#!/usr/bin/env python3
"""compare_sweep.py [--list-same]: every output of this sweep (fd407f1bc0) against the saved base output (d0b8c6e0d0) of the same name.

Baseline = out/<dir>/<stem>.base-<jdk>.{txt,stderr}: engine d0b8c6e0d0 (copied from the 2026-10-07 sweep's arm 'main', the 5 client-jar repros re-run here).
New = out/<dir>/<stem>.new-<jdk>.{txt,stderr}: engine fd407f1bc0. SWEEP_OUT=out-extra compares the probes.
Normalization: compare.py's (run header, versions, SHAs, JVM warnings, temp ids, ports, timestamps, every number followed by a time or rate
unit), plus this sweep's own: LSMTreeIndex 'threadId=N' log ids, the '# cmd:' line (script paths differ), the runner 'image ...' line.
Prints one line per file pair, SAME / DIFFERS / NEWMISSING / BASEMISSING, then the unified diff for DIFFERS.
"""
import difflib, glob, os, re, sys
S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, S)
import compare as C  # noqa: E402

BASE = os.path.join(S, os.environ.get("SWEEP_OUT", "out"))
NEW = os.path.join(S, os.environ.get("SWEEP_OUT", "out"))


def norm(path):
    out = []
    for l in C.norm(path, True):
        if l.startswith("# cmd:") or l.startswith("image "):
            continue
        out.append(re.sub(r'threadId=\d+', 'threadId=<N>', l))  # 2026-10-09: log thread ids
    return out


def main():
    rows = {"SAME": 0, "DIFFERS": 0, "NEWMISSING": 0}
    want = sys.argv[1:] and not sys.argv[1].startswith("--") and sys.argv[1] or ""
    for bf in sorted(glob.glob(os.path.join(BASE, "**", "*.base-*"), recursive=True)):
        ext = bf.rsplit(".", 1)[1]
        if ext not in ("txt", "stderr"):
            continue
        rel = os.path.relpath(bf, BASE)
        if want and want not in rel:
            continue
        nf = os.path.join(NEW, rel.replace(".base-", ".new-"))
        if not os.path.exists(nf):
            print(f"NEWMISSING {rel}")
            rows["NEWMISSING"] += 1
            continue
        a, b = norm(bf), norm(nf)
        if a == b:
            rows["SAME"] += 1
            if "--list-same" in sys.argv:
                print(f"SAME {rel}")
            continue
        rows["DIFFERS"] += 1
        print(f"DIFFERS {rel}")
        for d in difflib.unified_diff(a, b, "base", "new", n=0, lineterm=""):
            print("    " + d)
    # files in the new tree with no baseline
    for nf in sorted(glob.glob(os.path.join(NEW, "**", "*.new-*"), recursive=True)):
        rel = os.path.relpath(nf, NEW)
        if not os.path.exists(os.path.join(BASE, rel.replace(".new-", ".base-"))):
            print(f"BASEMISSING {rel}")
    print("TOTAL", rows)


main()
