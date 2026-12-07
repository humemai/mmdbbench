#!/usr/bin/env bash
# REMOVE WHEN: the which-package-ab-laptop study is finished. selftest.sh: plumbing-only check of score.py on SYNTHETIC rounds (no benchmark, no claim): 15 fake rounds of units cold and oltp_s where B (JVM) is 10x / 1.3x A on some figures and
# Z equals A; SCORE_NOISE=none. Run it only through quiet_build (plain, not MEASURE): NEED_GB=1 JOB_MEM_GB=2 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./selftest.sh   -> prints the generated ab-score.md; expect `native faster` on cold_first_query_ms, `no difference` on oltp_select_id_s, last line ok or WEAK.
H=$(cd "$(dirname "$0")" && pwd); S=$HOME/build-scratch/which-package-selftest; rm -rf "$S"; mkdir -p "$S/ab"; echo "cold oltp_s" > "$S/units.txt"
python3 -I - "$S" <<'PY'
import json, random, sys
S = sys.argv[1]; rng = random.Random(5)
fig = {"cold": {"cold_first_query_ms": (300, 10.0), "cold_rss_mib": (90, 2.0)},
       "oltp_s": {"oltp_lookup_key_s": (0.5, 1.3), "oltp_select_id_s": (4.0, 1.0), "oltp_update_s": (1.0, 1.0), "oltp_create_s": (2.0, 0.8), "peak_rss_mib": (150, 1.5)}}
for k in range(15):
    for wl, fs in fig.items():
        for arm in "ABZ":
            t = "".join(f"\nRESULT {n} {base * (f if arm == 'B' else 1) * rng.gauss(1, 0.02):.9g} x\n" for n, (base, f) in fs.items())
            open(f"{S}/ab/{wl}.{arm}.{k}.txt", "w").write(t + f"\nINFO {wl} arm={arm} heap_max_mib=15540\n\nCHECK ok {wl}\n")
            t0 = 1.8e9 + k * 1000 + "ABZ".index(arm) * 100
            json.dump({"t0": t0, "t1": t0 + 30, "pkg_c": 50, "throttle_ms": 0}, open(f"{S}/ab/{wl}.{arm}.{k}.meta", "w"))
PY
SCORE_NOISE=none python3 -I "$H/score.py" "$S"; echo "score.py rc=$?"
