#!/usr/bin/env python3
"""vec_table.py TAG [TAG ...]: one markdown row per compaction episode of out/<TAG>.txt (CompactionUnderLoad vector kind) plus
out/<TAG>.parks.txt (parks.py), and one row per run for the control windows and the final check.

Per compaction: live vectors before, compaction ms, swap (the writer's file-lock wait start) ms from compaction start,
wrong answers and their window, distinct stream docs missed, longest writer file-lock wait and reader index read-lock wait.
Per run: longest reader read-lock and writer index-lock / file-lock wait in the control windows, the final check."""
import os, re, sys

H = os.path.dirname(os.path.abspath(__file__))


def num(s):
    return int(s.replace(",", ""))


rows, runs = [], []
for tag in sys.argv[1:]:
    t = open(os.path.join(H, "out", tag + ".txt")).read()
    pk = open(os.path.join(H, "out", tag + ".parks.txt")).read() if os.path.exists(os.path.join(H, "out", tag + ".parks.txt")) else ""
    eng = re.search(r"^engine \S+ (\w{10})\w*, java (\S+)", t, re.M)
    build = f"{eng.group(1)} JDK {eng.group(2).split('.')[0]}"
    n = re.search(r", n (\d+),", t).group(1)
    # episodes
    eps = re.split(r"\nEPISODE ", t)[1:]
    wrongwin = {int(m.group(1)): m.group(0) for m in re.finditer(r"^  EPISODE (\d+): .*$", t, re.M)}
    pke = {}
    for m in re.finditer(r"^EPISODE (\d+) (\S+).*?(?=^EPISODE |\Z|^  EPISODE)", pk, re.M | re.S):
        pke[int(m.group(1))] = m.group(0)
    ctl_r, ctl_w, ctl_f = [], [], []
    for e in eps:
        i = int(e.split()[0]); name = e.split()[1]
        p = pke.get(i, "")
        def mx(cls, who):
            v = [float(x) for x in re.findall(rf"{who}\s+{re.escape(cls)}\S*\s+n=\s*\d+ sum=\s*[\d.]+ ms max=\s*([\d.]+) ms", p)]
            return max(v) if v else 0.0
        if name.startswith("ctl"):
            ctl_r.append(mx("rwlock-read@", "reader")); ctl_w.append(mx("rwlock-write@", "writer")); ctl_f.append(mx("file-lock", "writer"))
            continue
        c = re.search(r"compaction ([\d.]+) ms", e)
        before = re.search(r"before: totalVectors=(\d+)", e).group(1)
        sw = re.search(r"writer file-lock\s+n=\s*\d+ sum=\s*[\d.]+ ms max=\s*([\d.]+) ms ([+-]\d+) ms from compaction start", p)
        rd = re.search(r"reader rwlock-read@\S+\s+n=\s*\d+ sum=\s*[\d.]+ ms max=\s*([\d.]+) ms ([+-]\d+) ms", p)
        w = wrongwin.get(i, "")
        wm = re.search(r"(\d+) wrong \(static (\d+), stream (\d+); (\d+) distinct stream docs.*first at ([+-][\d.]+) ms, last at ([+-][\d.]+) ms", w)
        win = f"{wm.group(5)} to {wm.group(6)} ms ({(float(wm.group(6)) - float(wm.group(5))) / 1000:.1f} s)" if wm else "none"
        rows.append(f"| {build} | {n} | {i} | {num(before):,} | {float(c.group(1)) / 1000:.1f} s | {('+' + str(int(sw.group(2)))) if sw else '?'} ms | "
                    f"{(num(wm.group(1)) if wm else 0):,} (static {wm.group(2) if wm else 0}) | {(num(wm.group(4)) if wm else 0):,} | {win} | "
                    f"{sw.group(1) if sw else '?'} ms | {rd.group(1) if rd else '?'} ms |")
    fc = re.findall(r"^FINAL CHECK \((open|after close and reopen)\): records ([\d,]+) \(model ([\d,]+)\); index countEntries ([\d,]+).*?stream (\d+) of ALL ([\d,]+);.*?duplicate RIDs (\d+); phantom RIDs (\d+)", t, re.M)
    fcs = "; ".join(f"{k}: records {a} (model {b}), countEntries {ce}, stream missing {sm} of {sa}, dup {d}, phantom {ph}" for k, a, b, ce, sm, sa, d, ph in fc)
    runs.append(f"| {build} | {n} | {max(ctl_r):.1f} ms | {max(ctl_w):.1f} ms | {max(ctl_f):.1f} ms | {fcs} |")

print("| build | n | episode | live vectors before | compaction | swap at | wrong answers | distinct records missed | wrong-answer window from compaction start | writer file-lock wait | reader read-lock wait |")
print("|---|---|---|---|---|---|---|---|---|---|---|")
print("\n".join(rows))
print()
print("| build | n | control: reader read-lock max | control: writer index-lock max | control: writer file-lock max | final check |")
print("|---|---|---|---|---|---|")
print("\n".join(runs))
