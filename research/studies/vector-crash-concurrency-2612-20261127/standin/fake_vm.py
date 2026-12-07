#!/usr/bin/env python3
"""Stand-in for the runtime in the dry run of the kit: takes the same arguments as the study programs and writes made-up result lines. It loads no
engine and measures nothing. VC_DRY_FAULT: null (one killed run of study A and one cell of B report a row without an id), recall (one kill point
below its matched controls), nocontrol (controls far from the row counts), few (one kill point short of valid kills), crash (one cell exits 1)."""
import os
import sys

args = sys.argv[2:]
jdk = sys.argv[1]
fault = os.environ.get("VC_DRY_FAULT", "")
program = next(a for a in args if a in ("CrashStudy", "ConcStudy"))
rest = args[args.index(program) + 1:]
mode = rest[0]
if mode == "seed":
    os.makedirs(rest[1], exist_ok=True)
    print(f"SEEDED {rest[1]} n0 {rest[2]}")
elif mode == "drive":
    _, v, kp, iters, _tmpl, _root, _n0, out = rest[:8]
    with open(out, "a") as f:
        if kp == "calib":
            f.write(f"D_MS=1500 jdk={v} n=5\n")
        else:
            n = int(iters) - (1 if fault == "few" and kp == "insert" else 0)
            for i in range(1, n + 1):
                # controls spread over 5,000 to 12,000 rows; killed runs sit between 7,000 and 9,000; recall falls with the rows
                rows = 5000 + int(7000 * (i - 1) / max(1, int(iters) - 1)) if kp == "control" else 7000 + (i * 400) % 2000
                if fault == "nocontrol" and kp == "control":
                    rows += 100000
                recall = 1.0 - rows / 100000
                if fault == "recall" and kp == "swap" and i == 1:
                    recall -= 0.10
                nulls = 1 if fault == "null" and kp == "rebuild" and i == 1 else 0
                f.write(f"RUN kp={kp} jdk={v} attempt={i} rb_alive_at_kill=1 ms_since_rb_on=1500 ms_since_rb_off=-1 ms_since_gf=5 last_marker=ACK d_cal_ms=1500 "
                        f"child_null_rows={nulls} valid=1 verify_exit=0 verify_wall_ms=1 label=x n0=5000 open_ms=1 first_q_ms=2 second_q_ms=1 settle_ms=3 rows={rows} "
                        f"lost=0 graph_miss=1 graph_miss_recent=0 ghost=0 recall_mean={recall:.4f} null_rows=0 verify_exception=0\n")
elif mode in ("cell", "many"):
    label = rest[-1]
    if fault == "crash" and label.startswith("m-M4-p4"):
        sys.exit(1)
    nulls = 1 if fault == "null" and label.startswith("h-n1000-") else 0
    print(f"RES cell={label} hang=0 exceptions=0 workers_failed=0 null_rows={nulls} count_mismatch=0 final_miss=0 async_rebuilds=2 inline_rebuilds=0 "
          "query_ops_per_s=100.0 rebuilds_per_s=1.0")
    print(f"LAT cell={label} kind=q_same phase=idle n=10 p50_ms=1.0 p99_ms=2.0 max_ms=3.0")
else:
    sys.exit(f"stand-in: unknown mode {mode}")
