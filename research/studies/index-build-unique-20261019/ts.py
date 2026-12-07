# REMOVE WHEN: the unique-string-key CREATE INDEX slowdown (2026-10-19) is filed or dropped. Timestamps stdin lines (seconds since start).
import sys, time, re
t0 = time.time()
for l in sys.stdin.buffer:
    l = l.decode(errors="replace")
    for m in re.finditer(r"processed (\d+) records", l): print(f"P {time.time()-t0:.2f} {m.group(1)}", flush=True)
    for m in re.finditer(r"(LOAD.*|BUILD_MS.*)", l): print(f"{time.time()-t0:.2f} {m.group(1)}", flush=True)
