# REMOVE WHEN: the #10332/#10333 merge verification is posted. Writes mv-1033x.md from out/02c5cc9a69-*.txt and the pre-verified head's out/78bc7bb61d-*.txt.
import re
from pathlib import Path
H = Path(__file__).resolve().parent / "out"; N, P = "02c5cc9a69", "78bc7bb61d"
fx = {p: re.search(r"RESULT repro\d+ (FIXED[^:]*)", (H / f"{N}-{p}.txt").read_text()).group(1) for p in ("r10315", "r10302", "r10304")}
assert all(v.startswith("FIXED") for v in fx.values())
same = {p: re.search(r"RESULT repro\d+ (FIXED[^:]*)", (H / f"{P}-{p}.txt").read_text()).group(1) == fx[p] for p in fx}
assert all(same.values())
e = re.search(r"DONE seeds 1\.\.(\d+): (\d+) of (\d+) runs with a wrong edge list", (H / f"{N}-edge.txt").read_text()).groups()
g = re.search(r"DONE mode none seeds 1\.\.(\d+) threads (\d+) vertices (\d+) updates true bad runs (\d+)", (H / f"{N}-gav.txt").read_text()).groups()
assert e[1] == "0" and g[3] == "0"
body = f"""**Verified on main `{N}`, which contains this merge (`cdd5bdc0ef`) and #10333's: fixed as on the head `{P}` I checked above.** CI-built jars, embedded, eclipse-temurin 25 (`-XX:+UseCompactObjectHeaders`).

- The #10315 window and the #10302 / #10304 reproductions print the same as on `{P}`: each delete through a stale edge list is refused (`{fx['r10315']}`).
- Edge lists after concurrent deletes (`EdgeListCrossDelete`, seeds 1-{e[0]}): {e[1]} of {e[2]} runs wrong; the same with a Graph Analytical View (`GavCrossDelete`, {g[1]} threads, {g[2]} vertices, seeds 1-{g[0]}): {g[3]} bad runs.
"""
(H.parent / "mv-1033x.md").write_text(body); print(body)
