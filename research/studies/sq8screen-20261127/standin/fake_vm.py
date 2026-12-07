#!/usr/bin/env python3
"""Stand-in for both runtimes in the dry run of the kit: reads the options of a run and writes a made-up result file in the harness's line format.
It loads no engine and measures nothing. SQ_DRY_FAULT=fail exits 1 for one run; =floor reports the 0.95 target of dbpedia768 as status floor."""
import os
import sys

runtime, rest = sys.argv[1], sys.argv[2:]
flags = [a for a in rest if a.startswith("-X")]
opts = {rest[i][2:]: rest[i + 1] for i in range(len(flags), len(rest), 2)}
fault = os.environ.get("SQ_DRY_FAULT", "")
name = opts["data"].rsplit("/", 1)[1]
rows = {"sift128cos-100k": 100000, "sift128cos-1m": 1000000, "real100k": 100000, "real1m": 999000}[name]
sq8 = opts["quant"] == "sq8"
rnd = int(opts["out"].rsplit("-r", 1)[1].split("-")[0])
jitter = 1 + 0.004 * (rnd % 3)
# made-up speeds: sq8 clearly faster on sift128, clearly slower on dbpedia768 at 1M, close elsewhere
factor = 0.80 if name.startswith("sift") else (1.25 if name == "real1m" else 0.97)
p50 = 100.0 * (factor if sq8 else 1.0) * jitter
cpus = next(line.split(":", 1)[1].strip() for line in open("/proc/self/status") if line.startswith("Cpus_allowed_list:"))
if fault == "fail" and sq8 and name == "real100k" and rnd == 2:
    sys.exit(1)
lines = [f"CPU model=\"stand-in\" logicalCpus=1 cpusAllowedList={cpus} availableProcessors=1",
         f"JVM maxHeapMiB=1 collectors=x args=[{', '.join(flags)}]",
         "VECTORAPI module=true kernels=vector lanes=8",
         "PARAMS " + " ".join(f"{k}={v}" for k, v in sorted(opts.items()) if k not in ("host-label", "out")),
         f"DATA source=file n={rows} dim=1 queries=1000 checksumFirst1000AndQuery0={abs(hash(rows)) % 10**8:08d}",
         f"BUILD load=rebuild addSeconds=1.0 settledSeconds=1.0 insertsPerSecondSettled=1 size={rows}",
         "MEMORY afterBuild heapUsedMB=10 heapCommittedMB=10 rssMB=100 rssPeakMB=120",
         f"MEMORY-INDEX searchBytes={rows * (5 if sq8 else 4)}",
         f"SEARCH kind=unfiltered share=none k=10 ef=100 recall={0.97 if sq8 else 0.98} p50us={p50:.0f} p99us={2 * p50:.0f}"]
for t in ("0.95", "0.99"):
    status = "floor" if fault == "floor" and name.startswith("real") and t == "0.95" else "ok"
    lines.append(f"MATCHED mode={'sq8' if sq8 else 'fp32'} target={t} status={status} p50us={p50:.3f} p99us={2 * p50:.3f}")
lines += ["MEMORY end rssPeakMB=130", "BENCH-SUMMARY status=OK failures=0 wallSeconds=1", "BENCH-END"]
with open(opts["out"], "w") as f:
    f.write("\n".join(lines) + "\n")
