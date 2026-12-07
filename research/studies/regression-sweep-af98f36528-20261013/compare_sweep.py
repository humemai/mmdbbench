#!/usr/bin/env python3
"""compare_sweep.py [--list-same]: every output of this sweep (main f06711687a) against the saved base output (main 89100cb279) of the same name.

Baseline = the previous sweep's (2026-10-09) arm 'new' outputs, read in place from regression-sweep-89100cb279-20261009/<out>/<dir>/<stem>.new-<jdk>.{txt,stderr}
(engine 89100cb279, same scripts, same JDK images; not copied), plus this sweep's own out/<dir>/<stem>.base-<jdk>.* for the repros added on 2026-10-10 (run on both arms here).
New = out/<dir>/<stem>.new-<jdk>.{txt,stderr}: engine 89100cb279. SWEEP_OUT=out-extra compares the probes.
Normalization: compare.py's (run header, versions, SHAs, JVM warnings, temp ids, ports, timestamps, every number followed by a time or rate
unit), plus this sweep's own: LSMTreeIndex 'threadId=N' log ids, the '# cmd:' line (script paths differ), the runner 'image ...' line.
Prints one line per file pair, SAME / DIFFERS / NEWMISSING / BASEMISSING, then the unified diff for DIFFERS.
"""
import difflib, glob, os, re, sys
S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, S)
import compare as C  # noqa: E402

PREV = os.path.join(S, "..", "regression-sweep-f06711687a-20261011", os.environ.get("SWEEP_OUT", "out"))
BASE = os.path.join(S, os.environ.get("SWEEP_OUT", "out"))
NEW = os.path.join(S, os.environ.get("SWEEP_OUT", "out"))


def norm(path):
    out = []
    for l in C.norm(path, True):
        if l.startswith("# cmd:") or l.startswith("image ") or l.startswith("# arm "):
            continue
        out.append(re.sub(r'threadId=\d+', 'threadId=<N>', l))  # 2026-10-09: log thread ids
    return out


def main():
    rows = {"SAME": 0, "DIFFERS": 0, "NEWMISSING": 0}
    want = sys.argv[1:] and not sys.argv[1].startswith("--") and sys.argv[1] or ""
    cand = {}  # relative name with '.new-' -> base file
    for bf in glob.glob(os.path.join(PREV, "**", "*.new-*"), recursive=True):
        cand[os.path.relpath(bf, PREV)] = bf
    for bf in glob.glob(os.path.join(BASE, "**", "*.base-*"), recursive=True):
        cand[os.path.relpath(bf, BASE).replace(".base-", ".new-")] = bf  # an own base run wins
    for relnew, bf in sorted(cand.items()):
        ext = bf.rsplit(".", 1)[1]
        if ext not in ("txt", "stderr"):
            continue
        rel = relnew.replace(".new-", ".base-")
        if rel.startswith("crash-recovery/") and ext == "stderr":
            continue  # the writer is killed at a different commit in every run: log counts differ by construction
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
        if os.path.relpath(nf, NEW) not in cand:
            print(f"BASEMISSING {rel}")
    print("TOTAL", rows)


main()
