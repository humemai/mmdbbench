"""summarize.py OUT_DIR...: counts of one or more runs of justinblethrow-cloud's vector-lifecycle-5397 fixture (run_fixture.sh run ...).

Every figure is read from the run's own files: RESULT.json (status, stage exit codes), <stage>/native.log (the engine's
`Building JVector graph index with N vectors` and `JVector graph index built successfully` lines), <stage>/phases.jsonl
(recordsVerified, recallAt10 per query, effectiveMutationsThreshold and graphRebuildCount from the stats snapshots) and the
JDK from PLAN.json (the runner records `java -version`). Timings are left out on purpose: his seconds include verification and the oracle.
Prints one markdown table per run and a one-line comparison with the figures of his RESULTS.md (same revision 313f23e234).
"""
import json
import re
import statistics
import sys
from pathlib import Path

STAGES = ("seed", "reopen_clean", "crash_writer", "recover", "reopen_after_recovery")
# his RESULTS.md, revision 313f23e234 (read from fixture/RESULTS.md, checked below)
HIS = {"builds": [8192, 8704, 9216, 9728, 10240, 10752], "thresholds": [1638, 1740, 1843, 1945]}


def jdk(out):
    m = re.search(r'openjdk version \\"([^\\"]+)\\"', (out / "PLAN.json").read_text())
    return m.group(1) if m else "?"


def run(out):
    out = Path(out)
    res = json.loads((out / "RESULT.json").read_text())
    exits = {s["mode"]: s["exit_code"] for s in res["stages"]}
    rows, all_builds, thresholds, java = [], [], [], {jdk(out)}
    for st in STAGES:
        d = out / st
        if not d.is_dir():
            continue
        log = (d / "native.log").read_text(errors="replace") if (d / "native.log").exists() else ""
        builds = [int(n) for n in re.findall(r"Building JVector graph index with (\d+) vectors", log)]
        done = log.count("JVector graph index built successfully")
        all_builds += builds
        phases = [json.loads(l) for l in (d / "phases.jsonl").read_text().splitlines() if l.strip()] if (d / "phases.jsonl").exists() else []
        recs, recalls, rebuilds = [], [], None
        for p in phases:
            if "recordsVerified" in p:
                recs.append(p["recordsVerified"])
                q = p.get("searches", {}).get("recallQueries", [])
                if q:
                    recalls.append(statistics.mean(x["recallAt10"] for x in q))
            sb = p.get("statsBefore")
            if p["phase"].startswith("mutation-") and sb:
                thresholds.append(sb["effectiveMutationsThreshold"])
            for k in ("stats", "statsAfterQueries"):
                if isinstance(p.get(k), dict) and "graphRebuildCount" in p[k]:
                    rebuilds = p[k]["graphRebuildCount"]
        rows.append((st, exits.get(st), recs, builds, done, recalls, rebuilds))
    return res["status"], rows, all_builds, thresholds, java


def main(dirs):
    rc = 0
    for o in (x for x in dirs if Path(x).is_dir()):
        status, rows, builds, thr, java = run(o)
        print(f"### {Path(o).name}: {status}, JDK {', '.join(sorted(java))}\n")
        print("| stage | exit | records verified | graph builds started (N) | builds completed | mean recall@10 per search phase | graphRebuildCount at close |")
        print("|---|---:|---|---|---:|---|---:|")
        for st, ex, recs, b, done, rec, rb in rows:
            print(f"| {st} | {ex} | {', '.join(map(str, recs)) or '-'} | {', '.join(map(str, b)) or 'none'} | {done} | {', '.join(f'{r:g}' for r in rec) or '-'} | {rb if rb is not None else '-'} |")
        print(f"\nthresholds {thr}; builds started {builds} (sum {sum(builds)})")
        if "main" in Path(o).name:
            same_b = builds == HIS["builds"]
            same_t = thr == HIS["thresholds"]
            print(f"vs his RESULTS.md: construction sizes {'match' if same_b else 'DIFFER'} ({HIS['builds']}), thresholds {'match' if same_t else 'DIFFER'} ({HIS['thresholds']})")
            rc |= 0 if (same_b and same_t and status == "PASS") else 1
        print()
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
