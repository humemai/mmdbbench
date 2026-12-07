"""Run counts and hours per claim from config.env (run: HOST=laptop|mini bash -c 'set -a; . ./config.env; uv run --no-project python est_runs.py'). Basis: the ladder's 168 laptop runs took 10876 s of lane time, 64.7 s a run."""
import os
E = os.environ
BASIS_S = 10876.2 / 168
cells = {"smoke": ["w1", "w4s", "sys"], "w1": ["w1"], "w2": ["w2"], "w3": ["w3"], "io": ["w4i"], "sys": ["sys"], "disk": ["w4s", "w4l"]}
# addendum 2026-12-06: the m- labels (mini only, PLACES_M)
if "PLACES_M" in E:
    cells.update({"m-smoke": ["w1", "w4i"], "m-w1": ["w1"], "m-w2": ["w2"], "m-w3": ["w3"], "m-io": ["w4i"]})
for out, cl in cells.items():
    reps = int(E["SMOKE_REPS"] if out.endswith("smoke") else E["REPS"])
    n = 0
    for c in cl:
        if c == "sys":
            n += reps * (len(E["SYS_S_cpu"].split()) + 2 + 3 * 2)
        elif c in ("w4s", "w4l"):
            n += reps * 4
        else:
            for name in (E["PLACES_M"] if out.startswith("m-") else E["PLACES"]).split():
                k = len((E[f"PLACE_M_{name}"] if out.startswith("m-") else E[f"PLACE_{name}"]).split())
                n += reps * (k + 2)
    secs = n * (BASIS_S if not out.endswith("smoke") else 12)
    print(f"{E['HOST']} {out}: {n} runs, about {secs / 3600:.2f} h")
