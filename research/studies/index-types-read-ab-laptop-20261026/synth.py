#!/usr/bin/env python3
"""REMOVE WHEN: the index-types-read-ab-laptop study is finished. synth.py OUTDIR [--rounds R] [--dry]: writes SYNTHETIC run files (no benchmark process ran) in the layout of OUTDIR/ab/<wheel>.<arm>.<k>.{txt,meta}, to test score.py (13 rounds) and
dry_report.py (--dry: rounds 0..1, dry.log and a README with the markers, in OUTDIR). The numbers are invented: they exercise the parsers, the ratios and the verdict words, never a claim."""
import json, os, random, sys, math
O = sys.argv[1]; R = int(sys.argv[sys.argv.index("--rounds") + 1]) if "--rounds" in sys.argv else 13; DRY = "--dry" in sys.argv
if DRY: R = 2
D = os.path.join(O, "dry/ab" if DRY else "ab"); os.makedirs(D, exist_ok=True); rng = random.Random(5)
SH = {"pt_int_lbk": 60, "pt_int_sql": 140, "pt_str_lbk": 70, "pt_str_sql": 150, "miss_int_lbk": 50, "miss_int_sql": 120, "exists_int": 140, "in_int": 9000, "in_str": 11000, "range_int": 2500, "order_asc": 300, "order_desc": 320, "like_str": 600000, "range_str": 700, "grp_eq": 3000, "grp_count": 400, "ins_new": 90, "dup": 150}
SC = {"range_int", "order_asc", "order_desc", "like_str", "range_str"}  # scan on the hash arm
def mult(arm, sh):
    if arm == "D": return 4000 if sh in SC | {"pt_int_sql", "pt_str_sql", "grp_eq"} else 3000
    if arm == "B": return 3000 if sh in SC else (0.5 if sh.startswith(("pt_", "miss", "exists")) else 1.0)
    if arm == "C": return 1.05 if sh.startswith(("pt_", "miss", "exists")) else 1.0
    return 1.0
t = 1.7e9
for w in ("jvm", "native"):
    for k in range(R):
        for arm in "ABCDEFZ":
            kind = "A" if arm == "Z" else arm; refuses = kind in "ABEF"; lines = []; nq = {}; outc = {}
            for sh, b in SH.items():
                name = sh
                if sh == "dup" and not refuses: name = "dupacc"
                if w == "jvm" and kind == "D" and sh.endswith("_lbk"): outc[sh] = "refused:IllegalArgumentException"; continue
                outc[name] = "ran"; v = b * mult(kind, sh) * math.exp(rng.gauss(0, 0.01)) * (0.5 if w == "native" else 1.0); nq[name] = 100
                lines.append(f"RESULT {name}_us {v:.6g} us")
            q = 40.0 + (80.0 if kind in "BD" else 0.0)
            lines += [f"RESULT peak_rss_mib {1500 * math.exp(rng.gauss(0, 0.005)):.6g} MiB", "RESULT rss_open_mib 400 MiB", "RESULT open_s 2.5 s", f"RESULT query_s {q:.4g} s", f"RESULT db_bytes {4e8 + (3e7 if kind == 'E' else 0)} B", f"RESULT idx_bytes {1.1e8 + (5e6 if kind in 'BF' else 0)} B",
                      "RESULT bucket_bytes 2.9e8 B", f"RESULT jvm_heap_max_mib {15539 if w == 'jvm' else 0} MiB", f"RESULT wall_s {q + 12:.4g} s"]
            lines += [f"PLAN {p} index={int(kind != 'D')} FETCH FROM INDEX T[k]" for p in ("pt_int_sql", "pt_str_sql", "grp_eq", "in_int")] + [f"PLAN {p} index={int(kind in 'ACEZ' and p != 'like_str' and p != 'range_str')} x" for p in ("range_int", "order_asc", "like_str", "range_str")]
            lines.append(f"INFO read arm={arm} kind={kind} n=1000000 backend={w} version=26.11.1.dev0 heap_max_mib={15539 if w == 'jvm' else 0} hwm_reset=True outcomes={json.dumps(outc, separators=(',', ':'))} nq={json.dumps(nq, separators=(',', ':'))} "
                         f"dup_error={('DuplicatedKeyException: dup' if refuses else '')!r} grp_index={'NOTUNIQUE_HASH' if kind in 'BF' else 'NOTUNIQUE'} fallback=None notes=[]"); lines.append("CHECK ok read")
            open(f"{D}/{w}.{arm}.{k}.txt", "w").write("\n".join(lines) + "\n"); t += 90
            json.dump({"t0": t, "t1": t + 60, "pkg_c": 60 + rng.randrange(3), "throttle_ms": 0}, open(f"{D}/{w}.{arm}.{k}.meta", "w"))
if DRY:
    L = ["10:00:00 dry run starts (idle wait 3 s at most)"]; s = 10 * 3600
    for w in ("jvm", "native"):
        for kd in "ABCDEF": s += 20; L.append(f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d} template {w}-{kd} built in 18 s: TPL ok {w} {kd}")
    L.append("templates ok (12)")
    for k in (0, 1):
        for w in ("jvm", "native"):
            for arm in "ABCDEFZ": s += 14; L.append(f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d} {w} {arm} round {k} done")
    L.append("quiet_build exit 0"); open(f"{O}/dry.log", "w").write("\n".join(L) + "\n"); open(f"{O}/README.md", "w").write("x\n@@DRY@@\ny\n@@ESTIMATE@@\n")
