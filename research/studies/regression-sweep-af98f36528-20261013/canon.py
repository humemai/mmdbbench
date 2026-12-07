#!/usr/bin/env python3
"""canon.py OUT.txt: rewrite the stdout of one of the 2026-10-10 sweep additions in place into a form both compare_sweep.py (diff of normalized
stdout) and ab_stats.py (one 'N ms' figure per timing) read, and append the derived verdict lines. The original is kept as OUT.orig.
Keyed by the class named in the '# ... source:' header line (written by run1.sh). Header lines (#...) are passed through untouched."""
import re, shutil, statistics, sys

p = sys.argv[1]
src = open(p, errors="replace").read().splitlines()
shutil.copyfile(p, p[:-4] + ".orig")
cls = ""
for l in src:
    m = re.search(r"source: (\w+)\.java", l)
    if m:
        cls = m.group(1)
        break


def expand_ms(l):
    """'... 12 13 14 ms' and '... ms x5: 12 13 14' -> every number gets its own ' ms'."""
    m = re.search(r"((?:\d+ )+\d+) ms$", l)
    if m and " " in m.group(1):
        return l[:m.start()] + " ".join(n + " ms" for n in m.group(1).split())
    m = re.search(r"(ms x\d+: )((?:\d+ ?)+)$", l)
    if m:
        return l[:m.start(2)] + " ".join(n + " ms" for n in m.group(2).split())
    return l


def nums(l):
    return [float(x) for x in re.findall(r"(\d+(?:\.\d+)?) ms", l)]


out, extra = [], []
for l in src:
    if l.startswith("#"):
        out.append(l)
        continue
    if cls in ("GavPlanCache", "GavAsyncReopen"):
        l = expand_ms(l)
        l = re.sub(r'"(buildTimestamp|buildDurationMs)":\d+', r'"\1":<N>', l)
    elif cls == "VectorReopenCost":
        l = re.sub(r"\((\d+)K\)", "(<N>K)", l)
        if " disk: " in l:  # files of equal size come in any order: sort them
            head, tail = l.split(" disk: ", 1)
            l = head + " disk: " + " ".join(sorted(tail.split()))
        l = re.sub(r"recall@10 mean (\d\.\d\d)\d* min (\d\.\d)\d*", r"recall@10 mean \1 min \2", l)
    elif cls == "GavLifecycle":
        l = re.sub(r"\((\d+)K\)", "(<N>K)", l)
    elif cls == "CrashLifecycle":
        l = re.sub(r", last watermark \d+", "", l)
        l = re.sub(r"vertices \d+, max pid \d+", "vertices <N>, max pid <N>", l)
        l = re.sub(r"\(\d+, oracle \d+,", "(<N>, oracle <N>,", l)
    elif cls == "LsqbQ4Q7":
        m = re.match(r"(\S+(?: \(view\))?)\s+n=(\d+) median_ms=([\d.]+) min_ms=([\d.]+)", l)
        if m:
            l = f"{m.group(1)} n={m.group(2)} median {m.group(3)} ms min {m.group(4)} ms"
    out.append(l)

body = [l for l in out if not l.startswith("#")]
if cls == "GavPlanCache":
    # per block: fastest of the 3 warm runs before the write vs fastest of the 6 runs after the view is READY again; 'served' when within 2.5x
    # (a plan that stays on the no-view path is 4-5x slower in every one of the 6 runs; the minimum is robust against a cold JIT in the warm runs)
    blocks, cur = [], None
    for l in body:
        if l.startswith("RESULT query "):
            cur = {"name": "early" if "during rebuild" in l else "late", "warm": nums(l)}
            blocks.append(cur)
        elif cur is not None and "after READY again" in l:
            cur["after"] = nums(l)
    for b in blocks:
        if b.get("after"):
            ratio = min(b["after"]) / min(b["warm"])
            extra.append(f"VERDICT plan-cache {b['name']}: after READY again within 2.5x of the warm runs: {'yes' if ratio <= 2.5 else 'NO'}")
elif cls == "GavAsyncReopen":
    # a state is 'served' when its median 2-hop time is under half of the no-view median
    med = {}
    for l in body:
        m = re.match(r"RESULT (.*) 2-hop ms x5: (.*)$", l)
        if m:
            med[m.group(1)] = statistics.median(nums(l))
    if "no view" in med:
        for k, v in med.items():
            if k != "no view":
                extra.append(f"VERDICT served {k}: {'yes' if v < 0.5 * med['no view'] else 'NO'}")
if cls == "GavLsqbShape":
    # the raw times are on stderr (TIME lines); append them as figures for ab_stats.py (the ratio is dropped, the RESULT lines carry the verdict)
    try:
        for l in open(p[:-4] + ".raw", errors="replace").read().splitlines():
            m = re.search(r"(TIME \S+ \S+ nogav [\d.]+ ms view [\d.]+ ms) ratio", l)
            if m:
                extra.append(m.group(1))
    except OSError:
        pass
open(p, "w").write("\n".join(out + extra) + "\n")
