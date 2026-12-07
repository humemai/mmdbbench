#!/usr/bin/env python3
"""compare.py A B [--exact]: the RESULT rows of two OlapQ1 dumps. Same queries, same row order, same keys, same value types,
non-Double values equal; Double values equal bit for bit with --exact, else within a relative 1e-11 (the parallel scan sums
in a run-dependent order, so the unpatched engine differs from itself in the last digits)."""
import sys
def rows(p):
    return [l.rstrip("\n").replace("RESULT ", "", 1).split("\t") for l in open(p) if l.startswith("RESULT ")]
a, b = rows(sys.argv[1]), rows(sys.argv[2]); exact = "--exact" in sys.argv
bad, worst = 0, 0.0
if len(a) != len(b):
    print(f"row count {len(a)} vs {len(b)}"); sys.exit(1)
for ra, rb in zip(a, b):
    if len(ra) != len(rb) or ra[0] != rb[0]:
        print("shape", ra, rb); bad += 1; continue
    for x, y in zip(ra[1:], rb[1:]):
        kx, vx = x.split("=", 1); ky, vy = y.split("=", 1)
        sx, tx = vx.rsplit(":", 1); sy, ty = vy.rsplit(":", 1)
        if kx != ky or tx != ty:
            print("key/type", ra[0], x, y); bad += 1; continue
        if tx == "Double" and not exact:
            fx, fy = float(sx), float(sy)
            rel = abs(fx - fy) / max(abs(fx), abs(fy), 1e-300)
            worst = max(worst, rel)
            if rel > 1e-11:
                print("value", ra[0], x, y); bad += 1
        elif sx != sy:
            print("value", ra[0], x, y); bad += 1
print(f"{len(a)} rows, {bad} differences, worst relative double difference {worst:.2e}, {'exact' if exact else 'tolerance 1e-11'}")
sys.exit(1 if bad else 0)
