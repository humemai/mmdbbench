#!/usr/bin/env python3
"""verdict.py [SUMMARY]: applies the rule written in README.md BEFORE the runs to out/summary.txt (blocks '== LABEL rc=N ...'). Numbers are read from the summary, never typed.
Primary parallel arm P-t2 (-XX:ParallelGCThreads=2 = the two cores the container gets) against S-serial; P-tdef (default thread count) is reported for information.
Rule: both runs valid (rc 0, CHECK ok write, oom_killed false) AND
  WORTH PURSUING    gc_share(P-t2) <= 2/3 of gc_share(S-serial)  and  rss_hwm and cgroup peak of P-t2 <= 1.05 x S-serial
  MEMORY COST       gc_share ratio <= 2/3 but RSS or cgroup peak > 1.05 x: GC gain at a memory price, not a pass; the numbers go to the owner
  BORDERLINE        2/3 < ratio <= 0.80: rerun both arms once (README: untimed, so a rerun is cheap) before any statement
  NO                ratio > 0.80
Exit 0 always (a chain must not stop on the verdict); prints lines starting with 'VERDICT'."""
import re, sys
f = sys.argv[1] if len(sys.argv) > 1 else __file__.rsplit("/", 1)[0] + "/out/summary.txt"
blocks, cur = {}, None
for line in open(f, errors="replace").read().splitlines():
    m = re.match(r"== (\S+) rc=(\d+)", line)
    if m: cur = blocks.setdefault(m.group(1), {"rc": int(m.group(2)), "lines": []}); continue
    if cur is not None: cur["lines"].append(line)
def val(b, key, pat=r"(-?\d+(?:\.\d+)?)"):
    for l in b["lines"]:
        m = re.search(key + r"\s+" + pat, l)
        if m: return float(m.group(1))
    return None
def info(label):
    b = blocks.get(label)
    if not b: return None
    ok = b["rc"] == 0 and any("CHECK ok write" in l for l in b["lines"]) and any(re.search(r"oom_killed\s+false", l) for l in b["lines"])
    return {"ok": ok, "share": val(b, "gc_share_of_write_wall", r"(\d+(?:\.\d+)?)%"), "rss": val(b, "rss_hwm_mib"), "cg": val(b, "cgroup_memory_peak_mib"),
            "wall": val(b, "write_wall_s_UNTIMED"), "young": val(b, "young_gcs"), "full": val(b, "full_gcs"), "thr": val(b, "parallel_gc_threads")}
S, P, Q = info("S-serial"), info("P-t2"), info("P-tdef")
def show(n, i): print(f"VERDICT arm {n}: " + ("missing" if not i else f"valid={i['ok']} gc_share={i['share']}% young={i['young']} full={i['full']} rss_hwm={i['rss']} cgroup_peak={i['cg']} wall_s_UNTIMED={i['wall']} threads={i['thr']}"))
show("S-serial", S); show("P-t2", P); show("P-tdef", Q)
if not (S and P and S["ok"] and P["ok"] and S["share"] and P["share"] and S["rss"] and S["cg"] and P["rss"] and P["cg"]): print("VERDICT INVALID: a primary arm is missing or failed; look at out/*.out"); sys.exit(0)
r = P["share"] / S["share"]; rr = P["rss"] / S["rss"]; cr = P["cg"] / S["cg"]
print(f"VERDICT ratios P-t2/S-serial: gc_share {r:.2f}  rss_hwm {rr:.2f}  cgroup_peak {cr:.2f}")
if Q and Q["ok"] and Q["share"]: print(f"VERDICT info P-tdef/S-serial: gc_share {Q['share'] / S['share']:.2f}  rss_hwm {Q['rss'] / S['rss']:.2f}  cgroup_peak {Q['cg'] / S['cg']:.2f}")
mem_ok = rr <= 1.05 and cr <= 1.05
print("VERDICT " + (("WORTH PURSUING" if mem_ok else "MEMORY COST (GC gain, RSS/cgroup above 1.05x)") if r <= 2 / 3 else ("BORDERLINE (rerun both arms once)" if r <= 0.80 else "NO")))
