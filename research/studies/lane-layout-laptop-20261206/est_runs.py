"""Run counts and hours per claim from config.env (run: HOST=laptop bash -c 'set -a; . ./config.env; uv run --no-project python est_runs.py'). Basis: the ladder's 168 laptop runs took 10876 s of lane time, 64.7 s a run."""
import os
E = os.environ
BASIS_S = 10876.2 / 168
cells = {"l-smoke": ["w1", "w4i"], "l-w1": ["w1"], "l-w2": ["w2"], "l-w3": ["w3"], "l-io": ["w4i"]}
tot = 0.0
for out, cl in cells.items():
    reps = int(E["SMOKE_REPS"] if out.endswith("smoke") else E["REPS"])
    n = 0
    for c in cl:
        for name in E["PLACES_L"].split():
            k = len(E[f"PLACE_L_{name}"].split())
            n += reps * (k + 2)
    secs = n * (BASIS_S if not out.endswith("smoke") else 12)
    tot += secs
    print(f"{E['HOST']} {out}: {n} runs, about {secs / 3600:.2f} h")
print(f"{E['HOST']} all five claims: about {tot / 3600:.2f} h")
