#!/usr/bin/env python3
"""build_prereg.py BUILT_SUMS_SHA256: writes PREREG.md (the comment to post on humemai/mmdbbench#164) from PREREG.md.in. Every number of the filled places comes
from study/targets.json, study/judge.py, odds.out.txt, and plan.out.txt; BUILT_SUMS_SHA256 is the hash that build.sh prints for the built study folder.
It refuses an unfilled place, an em dash, an odds file made with other constants, and a missing odds line. Standard library only."""
import datetime
import hashlib
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "study"))
sys.dont_write_bytecode = True
import judge  # noqa: E402

NAMES = {"composed_qdrant_neo4j.atomicity": "Neo4j with Qdrant, atomicity (e2)", "surrealdb_e2_server.atomicity": "SurrealDB server, atomicity (e2)",
         "mongodb_graph.oltp.strict": "MongoDB graph transactions, strict (l2 sf1)", "arangodb_graph.oltp.strict": "ArangoDB graph transactions, strict (l2 sf1)",
         "mongodb_graph.oltp": "MongoDB graph transactions, relaxed (l2 sf1)"}
LOCKED = ["select.py", "inputs/cmp-solo-20261127.tar", "inputs/cmp-phaseP-walls-20261127.txt", "study/targets.json", "plan.py", "study/order-smoke.json",
          "study/order.json", "claims.tsv", "plan.out.txt", "study/judge.py", "odds.py", "odds.out.txt", "study/cell_run.py", "study/pilot_run.py", "study/probes.py",
          "study/run_ab.sh", "study/preflight.sh", "build.sh", "inputs/spread195.py", "inputs/spread195.out.txt", "PREREG.md.in", "build_prereg.py"]


def odds_table(text):
    """{(section, world, truth): (pass, fail, undecided)} from odds.out.txt."""
    out, section, world = {}, None, None
    for line in text.splitlines():
        if line.startswith("ONE TARGET"):
            section = 1
        elif line.startswith("A CLASS OF TWO"):
            section = 2
        elif line.startswith("THE WHOLE PILOT"):
            section = None
        elif section and re.match(r"^  \S", line):
            world = line.strip()
        elif section:
            g = re.match(r"^    (\S.*?)\s{2,}([\d.]+)\s+([\d.]+)\s+([\d.]+)$", line)
            if g:
                out[(section, world, g.group(1))] = tuple(float(g.group(i)) for i in (2, 3, 4))
    return out


def main():
    built = sys.argv[1]
    assert re.fullmatch(r"[0-9a-f]{64}", built), "the sha256 of the built SHA256SUMS"
    tg = json.loads((HERE / "study" / "targets.json").read_text(encoding="utf-8"))["targets"]
    odds = (HERE / "odds.out.txt").read_text(encoding="utf-8")
    plan = (HERE / "plan.out.txt").read_text(encoding="utf-8")
    assert f"judge.py: bound {judge.BOUND}, rounds {judge.ROUNDS}, at least {judge.MIN_PAIRS} pairs" in odds, "odds.out.txt was made with other constants"
    assert f"CHOSEN: bound {judge.BOUND * 100:.0f} percent, {judge.ROUNDS} rounds" in odds
    assert datetime.datetime.fromtimestamp(judge.DEADLINE_UTC, datetime.timezone.utc).isoformat() == "2026-12-18T15:00:00+00:00"
    spread = (HERE / "inputs" / "spread195.out.txt").read_text(encoding="utf-8")
    assert "of those with a median wall of at least 60 s: 98" in spread and "p75 of the cells of 60 s or more = 0.0199" in spread, "the noise figure"
    t = odds_table(odds)
    ref = "sigma 1.99% (reference)"

    targets = ["| Cell | Class | Solo wall, s (each run) | Spread | Busy cores |", "| --- | --- | --- | --- | --- |"]
    seen = ["| Cell | `compare2` wall, s (one run) | Over median solo wall |", "| --- | --- | --- |"]
    order = {"compute": 0, "disk I/O": 1, "cache and latency": 2}
    for c in sorted(tg, key=lambda c: (order[c["klass"]], c["wall_s"])):
        targets.append(f"| {NAMES[c['id']]} | {c['klass']} | {c['wall_s']:.0f} ({', '.join(str(x) for x in c['solo_walls_s'])}) | {c['spread'] * 100:.2f}% | {c['cores']:.2f} |")
        seen.append(f"| {NAMES[c['id']]} | {c['phase_p_wall_s']} | {c['phase_p_wall_s'] / c['wall_s']:.3f} |")

    cases = [("noise 1%, no shift", "sigma 1.0%", "A no shift"), ("noise 1%, shift of half the bound", "sigma 1.0%", "B both arms at half the bound"),
             ("noise 1%, shift of twice the bound", "sigma 1.0%", "F both arms at twice the bound"),
             ("**planning noise 1.99%**, no shift", ref, "A no shift"), ("planning noise, shift of half the bound", ref, "B both arms at half the bound"),
             ("planning noise, shift at the bound", ref, "D both arms at the bound"), ("planning noise, compute arm only at twice the bound", ref, "E compute arm only at twice the bound"),
             ("planning noise, shift of twice the bound", ref, "F both arms at twice the bound"),
             ("noise 3%, no shift", "sigma 3.0%", "A no shift"), ("noise 3%, shift of twice the bound", "sigma 3.0%", "F both arms at twice the bound"),
             ("noise 1% with 1% stage drift, no shift", "1.0%, stage shift 1%", "A no shift"), ("noise 1%, compare runs twice as noisy, no shift", "1.0%, compare noise x2", "A no shift"),
             ("noise 1%, 5% of runs outliers, no shift", "1.0%, outliers 5% of runs", "A no shift"), ("noise 1%, 10% of runs invalid, no shift", "1.0%, 10% runs invalid", "A no shift"),
             ("all of the bad cases at once, no shift", "pessimistic: 1.99%, x2, stage 1%, outlier 5%, invalid 10%", "A no shift"),
             ("all of the bad cases at once, twice the bound", "pessimistic: 1.99%, x2, stage 1%, outlier 5%, invalid 10%", "F both arms at twice the bound")]
    c2 = ["| Case | PASS | FAIL | UNDECIDED |", "| --- | --- | --- | --- |"] + [f"| {n} | {t[(2, w, x)][0]:.1f} | {t[(2, w, x)][1]:.1f} | {t[(2, w, x)][2]:.1f} |" for n, w, x in cases]
    c1 = ["| Case | PASS | FAIL | UNDECIDED |", "| --- | --- | --- | --- |"] + [
        f"| {n} | {t[(1, w, x)][0]:.1f} | {t[(1, w, x)][1]:.1f} | {t[(1, w, x)][2]:.1f} |" for n, w, x in cases if n.startswith(("**planning", "planning"))]

    def pilot(world, truth):
        part = odds[odds.index("THE WHOLE PILOT"):odds.index("THE BOUND OF THE FIRST")]  # one line per world and truth: no match may span lines
        g = re.search(r"^  " + re.escape(world) + r"[ \t]+" + re.escape(truth) + r"[ \t]+([\d.]+)[ \t]+([\d.]+)[ \t]+([\d.]+)$", part, re.M)
        assert g, (world, truth)
        return [float(x) for x in g.groups()]

    all_ref, any_ref, pass_ref = pilot(ref, "A no shift")
    assert any_ref >= all_ref >= pass_ref, (all_ref, any_ref, pass_ref)
    all1 = pilot("sigma 1.0%", "A no shift")
    old3 = re.search(r"THE BOUND OF THE FIRST REGISTRATION.*?sigma 1\.99%:\s+([\d.]+)", odds, re.S).group(1)

    def hours(label):
        g = re.search(r"^  " + re.escape(label) + r"\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)", plan, re.M)
        assert g, label
        return " / ".join(g.groups())

    def triple(pattern):
        g = re.search(pattern, plan)
        assert g, pattern
        return " / ".join(g.groups())

    smoke = [float(a) + float(b) for a, b in zip(hours("smoke solo").split(" / "), hours("smoke compare").split(" / "))]
    sums = "\n".join(f"{hashlib.sha256((HERE / f).read_bytes()).hexdigest()}  {f}" for f in LOCKED)
    sums += f"\n{built}  SHA256SUMS of the built study folder"
    low, high = 1 / (1 + judge.BOUND), 1 + judge.BOUND
    fill = {"BOUND": f"{judge.BOUND * 100:.0f}", "ROUNDS": str(judge.ROUNDS), "SEED": "20261127", "MINPAIRS": str(judge.MIN_PAIRS), "TOPUPS": {2: "two"}[judge.TOPUPS],
            "LOW": f"{low:.3f}", "HIGH": f"{high:.3f}", "THROTTLE": f"{judge.THROTTLE_SHARE * 100:.0f}", "COVER": f"{judge.COVERAGE * 100:.0f}",
            "TARGETS": "\n".join(targets), "SEEN": "\n".join(seen), "CLASS2": "\n".join(c2), "CLASS1": "\n".join(c1), "OLD3": old3,
            "P_PASS": f"{t[(2, ref, 'A no shift')][0]:.1f}", "P_FAIL": f"{t[(2, ref, 'F both arms at twice the bound')][1]:.1f}",
            "P_EDGE": f"{math.ceil(max(v[1] for k, v in t.items() if k[0] == 2 and k[2] == 'D both arms at the bound'))}",
            "ANY": f"{any_ref:.1f}", "ALL": f"{all_ref:.1f}", "ALL1": f"{min(all1[0], all1[1]):.0f}",
            "ODDS": odds.rstrip(), "H_SMOKE": " / ".join(f"{x:.1f}" for x in smoke), "H_SOLO": hours("rounds solo"), "H_COMPARE": hours("rounds compare"),
            "H_ALL": triple(r"smoke and six rounds\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)"),
            "H_TOP": triple(r"one top-up round of all targets \(solo \+ compare\) ([\d.]+) ([\d.]+) ([\d.]+)"),
            "H_CEIL": re.search(r"ceiling ([\d.]+) h", plan).group(1),
            "H_BATCH": re.search(r"central hours per queue call: (.*)", plan).group(1).replace("Q0", "smoke").replace("Q1", "rounds 1 to 4").replace("Q2", "rounds 5 and 6"),
            "HASHES": sums}
    text = (HERE / "PREREG.md.in").read_text(encoding="utf-8")
    for k, v in fill.items():
        text = text.replace(f"@{k}@", v)
    left = re.findall(r"@[A-Z0-9_]+@", text)
    assert not left, f"unfilled: {left}"
    assert ", " not in text, "em dash"
    assert len(text) < 65000, f"too long for one comment: {len(text)}"
    (HERE / "PREREG.md").write_text(text, encoding="utf-8")
    print(f"wrote PREREG.md: {len(text)} characters, sha256 {hashlib.sha256(text.encode()).hexdigest()}")


if __name__ == "__main__":
    main()
