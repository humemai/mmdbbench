"""rerun_conditions.py: conditions of every re-run row (tag 'rerun') of the refresh's quiet-window pass, from
refresh-clock.jsonl (cpuinfo_avg_freq of cpus 0-3, package temperature, suspend offset, MemAvailable) and watch.log
(running containers): per run, the median over its samples of the mean clock of the busy cores among 0-3 (a core
counts as busy in a sample when its cpuinfo_avg_freq is above 1 GHz), the package maximum, the suspend offset delta,
the minimum MemAvailable, and any container that is not the refresh's own (rf-*) seen during the run. Also the
refresh's own flags for the row (pair_flags rules are analyze.py's; this adds what that file does not read)."""
import json
import os
import statistics as st
from datetime import datetime, timezone

Q = os.path.dirname(os.path.abspath(__file__))
N = os.path.join(os.path.dirname(Q), "refresh-pin-vs-main-20261004")


def ts(s):
    s = s.replace("Z", "+00:00")
    return datetime.fromisoformat(s).astimezone(timezone.utc)


clock = [json.loads(l) for l in open(os.path.join(Q, "refresh-clock.jsonl"))]
clock = [c for c in clock if "avg_freq_khz_0_3" in c]
for c in clock:
    c["t"] = ts(c["ts"])
watch = []
for line in open(os.path.join(Q, "watch.log")):
    f = line.split()
    if len(f) >= 5 and f[4].startswith("containers="):
        watch.append((ts(f[0]), f[4][len("containers="):]))
rows = [json.loads(l) for l in open(os.path.join(N, "rows.jsonl"))]
rows = [r for r in rows if r.get("tag") == "rerun"]
print("| cell | rep | arm | rc | wall s | busy-core clock MHz (median) | pkg max C | suspend s | MemAvailable min GiB | foreign containers |")
print("|---|---|---|---|---|---|---|---|---|---|")
for r in rows:
    t0, t1 = ts(r["ts_start"]), ts(r.get("ts_end") or r["ts_start"])
    cs = [c for c in clock if t0 <= c["t"] <= t1]
    busy = [st.mean([f for f in c["avg_freq_khz_0_3"] if f > 1_000_000]) / 1000 for c in cs
            if any(f > 1_000_000 for f in c["avg_freq_khz_0_3"])]
    pk = max((c["pkg_temp_mC"] for c in cs if c.get("pkg_temp_mC")), default=None)
    sl = (cs[-1]["sleep_off_s"] - cs[0]["sleep_off_s"]) if len(cs) > 1 else None
    ma = min((c["mem_available_kb"] for c in cs), default=None)
    foreign = sorted({n for t, names in watch if t0 <= t <= t1 for n in names.split(",")
                      if n not in ("-", "") and not n.startswith("rf-")})
    clk = f"{st.median(busy):.0f}" if busy else "n/a"
    pkc = f"{pk / 1000:.0f}" if pk else "n/a"
    slc = f"{sl:.3f}" if sl is not None else "n/a"
    mac = f"{ma / 2**20:.1f}" if ma else "n/a"
    print(f"| {r['cell']} | {r['rep']} | {r['arm']} | {r.get('rc')} | {r.get('wall_s')} | {clk} | {pkc} | {slc} | {mac} | "
          f"{', '.join(foreign) or '-'} |")
