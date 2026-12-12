"""Check the published study kits: every Python file compiles, every shell script parses (bash -n), and a kit that
still carries a PENDING pin has a script that refuses it.

usage: python -I check_kits.py [DIR]    (default: ../studies, next to this file)

The final-wheel kits are published before the release they measure: a pin that is not yet known is written as PENDING in
config.env (or env.sh), and a run script (run_ab.sh, or a script it calls such as fetch_wheels.sh) must refuse to start while it
is PENDING. A kit that carries PENDING and has no such guard (a fill_* script does not count) would run on an unpinned wheel
without saying so. Exit 1 on any failure.
"""

import os
import subprocess
import sys

root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "studies")
bad = []
n_py = n_sh = n_pending = 0
for d, _, fs in sorted(os.walk(root)):
    for f in sorted(fs):
        p = os.path.join(d, f)
        if f.endswith(".py"):
            n_py += 1
            try:
                compile(open(p, encoding="utf-8").read(), p, "exec")
            except Exception as e:  # SyntaxError, ValueError
                bad.append(f"python does not compile: {p}: {str(e)[:80]}")
        elif f.endswith(".sh"):
            n_sh += 1
            r = subprocess.run(["bash", "-n", p], capture_output=True)
            if r.returncode:
                bad.append(f"bash -n fails: {p}: {r.stderr.decode()[:80].strip()}")
    # a kit directory: any config.env or env.sh with PENDING needs a PENDING guard in run_ab.sh
    for cfg in ("config.env", "env.sh"):
        if cfg in fs and "PENDING" in open(os.path.join(d, cfg), encoding="utf-8").read():
            n_pending += 1
            guards = [
                g
                for g in fs
                if g.endswith((".sh", ".py"))
                and not g.startswith("fill")
                and "PENDING" in open(os.path.join(d, g), encoding="utf-8").read()
            ]
            if not guards:
                bad.append(f"{d}: {cfg} has a PENDING pin but no run script refuses it")
for b in bad:
    print("FAIL", b)
print(f"{n_py} python files, {n_sh} shell scripts, {n_pending} kits with a PENDING pin, {len(bad)} failures")
sys.exit(1 if bad else 0)
