"""compare_ids.py: #9200 answers, from out/ids/SparseTopKIds-ARM-jdkJDK-r1.txt. For each JDK compares, query by query,
the top-10 ids in rank order of before (1addb51950) against after (ad42f5f32e), way by way (default, serial), and in the
after arm the window traversal (serial) against the classic one in the same JVM (classic: sparseVectorScoringWindow 0).
A query whose lists differ is classified: "same set, reordered" (and whether every swapped pair has bit-identical
scores, an exact tie, or scores within 1 ulp), or "different set" (the ids that left and entered, with their scores).
Also checks the before arm's ways against each other and JDK 25 against JDK 21 per arm.
Run: python3 compare_ids.py
"""
import glob
import math
import os
import re
import struct

H = os.path.dirname(os.path.abspath(__file__))


def load(arm, jdk):
    p = os.path.join(H, "out", "ids", f"SparseTopKIds-{arm}-jdk{jdk}-r1.txt")
    if not os.path.exists(p):
        return None, None
    t = open(p).read()
    rec = dict(re.findall(r"^recall@10 (\w+) ([\d.]+)$", t, re.M))
    ids = {}
    for way, q, lst in re.findall(r"^IDS (\w+) (\d+) (.*)$", t, re.M):
        ids[(way, int(q))] = [(int(x.split(":")[0]), struct.unpack(">f", bytes.fromhex(x.split(":")[1].zfill(8)))[0]) for x in lst.split(",") if x]
    return rec, ids


def ulps(a, b):
    ia = struct.unpack(">i", struct.pack(">f", a))[0]
    ib = struct.unpack(">i", struct.pack(">f", b))[0]
    return abs(ia - ib)


def diff(A, B, way_a, way_b, label):
    n_same = n_reord = n_set = 0
    notes = []
    for q in range(1000):
        a, b = A.get((way_a, q)), B.get((way_b, q))
        if a is None or b is None:
            continue
        ia, ib = [x[0] for x in a], [x[0] for x in b]
        if ia == ib:
            n_same += 1
            continue
        sa, sb = dict(a), dict(b)
        if set(ia) == set(ib):
            n_reord += 1
            # positions that differ: check the scores there are tied (bit-identical) or within a few ulps
            pos = [i for i in range(len(ia)) if ia[i] != ib[i]]
            sc = sorted({ulps(a[i][1], b[i][1]) for i in pos})
            notes.append(f"  q{q}: reordered at ranks {pos}; ids {[ia[i] for i in pos]} vs {[ib[i] for i in pos]}; "
                         f"scores {[a[i][1] for i in pos]} vs {[b[i][1] for i in pos]} (ulp distance at those ranks {sc})")
        else:
            n_set += 1
            out_ = [(i, sa[i]) for i in ia if i not in sb]
            in_ = [(i, sb[i]) for i in ib if i not in sa]
            notes.append(f"  q{q}: different set: only in first {out_}, only in second {in_}; 10th score {a[-1][1]} vs {b[-1][1]}")
    print(f"{label}: identical lists {n_same}, same set reordered {n_reord}, different set {n_set}")
    for x in notes[:20]:
        print(x)
    if len(notes) > 20:
        print(f"  ... {len(notes) - 20} more")


for jdk in (25, 21):
    rb, B = load("before", jdk)
    ra, A = load("after", jdk)
    print(f"## JDK {jdk}: recall@10 before {rb}, after {ra}")
    if B and A:
        diff(B, A, "default", "default", f"JDK {jdk} default: before vs after")
        diff(B, A, "serial", "serial", f"JDK {jdk} serial: before vs after")
        diff(A, A, "serial", "classic", f"JDK {jdk} after arm, same JVM: window (serial) vs classic (window 0)")
        diff(B, A, "serial", "classic", f"JDK {jdk} before serial vs after classic (window 0)")
        diff(B, B, "default", "serial", f"JDK {jdk} before arm: default vs serial")
        diff(A, A, "default", "serial", f"JDK {jdk} after arm: default vs serial")
    print()
for arm in ("before", "after"):
    _, X = load(arm, 25)
    _, Y = load(arm, 21)
    if X and Y:
        diff(X, Y, "serial", "serial", f"{arm}: JDK 25 vs JDK 21 (serial)")

# Exact comparison including score bits: the raw "id:scorebits" lists compared as strings, query by query.
print()
def raw(arm, jdk):
    p = os.path.join(H, "out", "ids", f"SparseTopKIds-{arm}-jdk{jdk}-r1.txt")
    return {(w, int(q)): lst for w, q, lst in re.findall(r"^IDS (\w+) (\d+) (.*)$", open(p).read(), re.M)} if os.path.exists(p) else None
for jdk in (25, 21):
    B, A = raw("before", jdk), raw("after", jdk)
    if not (B and A):
        continue
    for wa, wb, X, Y, lab in (("default", "default", B, A, "before vs after, default"), ("serial", "serial", B, A, "before vs after, serial"),
                              ("serial", "classic", A, A, "after, window vs classic (window 0), same JVM")):
        nd = sum(1 for q in range(1000) if X[(wa, q)] != Y[(wb, q)])
        print(f"JDK {jdk} {lab}: queries whose ids, order, or score bits differ: {nd} of 1000")
