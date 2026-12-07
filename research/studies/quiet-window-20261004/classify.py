"""classify.py OUTPUT EXPECT: verdict of one quiet-run.sh output, first word ok / void / dirty / incomplete.

void: the machine slept (CLOCK_BOOTTIME - CLOCK_MONOTONIC grew by more than 1 s across the run).
dirty: a container on another cpuset was running at the start or the end (QFOREIGN); the power profile was not
balanced at the start or the end; or memory was a confound by the p-slot harness's material rule (HUNT-PLAN 1b, swap
full by design): the run's own container stalled more than 1 ms, the host stall grew by more than max(1 ms, 0.01% of
the run's wall time), or the host swapped in more than 1,000 pages.
incomplete: the EXPECT string is missing from the output (the repro did not finish).
"""
import re
import sys

t = open(sys.argv[1]).read()
expect = sys.argv[2]
why = []


def num(pat, cast=float):
    m = re.search(pat, t)
    return cast(m[1]) if m else None


sl = num(r"QSLEEP .*delta=(-?[\d.]+)")
wall = num(r"QWALL wall_s=([\d.]+)") or 0.0
own = num(r"CGPRESS .*reading=(\d+)", int)
host = num(r"MEMPRESS .*? delta=(-?\d+) pswpin", int)
swp = num(r"MEMPRESS .*pswpin .* delta=(-?\d+)", int)
fs = re.search(r"QFOREIGN start=\[(.*?)\] end=\[(.*?)\]", t)
pw = re.search(r"POWER start=(\S+) .* end=(\S+) at", t)
if sl is None or sl > 1.0:
    print(f"void sleep_delta={sl}")
    sys.exit()
if expect not in t:
    print("incomplete")
    sys.exit()
if fs and (fs[1].strip() or fs[2].strip()):
    why.append(f"foreign=[{fs[1].strip()}|{fs[2].strip()}]")
if not pw or pw[1] != "balanced" or pw[2] != "balanced":
    why.append(f"power={pw[1] if pw else '?'}/{pw[2] if pw else '?'}")
if own is not None and own > 1000:
    why.append(f"own_stall_us={own}")
if host is not None and host > max(1000, wall * 1e6 * 1e-4):
    why.append(f"host_stall_us={host}")
if swp is not None and swp > 1000:
    why.append(f"pswpin={swp}")
print(("dirty " + " ".join(why)) if why else f"ok own_stall_us={own} host_stall_us={host} pswpin={swp} wall={wall}")
