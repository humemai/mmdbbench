"""Sum the Repro blocks and the two deterministic repros of one output folder. usage: summarize.py OUTDIR HEAD_SHA BASE_SHA BLOCKS SCENARIOS
Exit 1 when a cell is incomplete or a program ran another engine commit, JDK or cpu count than expected."""
import json
import re
import sys
from pathlib import Path

o = Path(sys.argv[1])
shas = {"head": sys.argv[2], "base": sys.argv[3]}
blocks, scen = int(sys.argv[4]), int(sys.argv[5])
problems = []
cells = {}
for build in ("base", "head"):
    for jdk in ("21", "25"):
        c = {k: 0 for k in ("scenarios", "scenariosWithMiss", "scenariosWithAnyProblem", "misses", "notFirst", "absent", "searchExceptions",
                            "insertFailures", "finalSweepMisses", "countMismatch", "dropErrors", "hung", "elapsedSec", "transient", "persistent",
                            "recovered", "unreachable", "blocks")}
        kinds = {}
        engines, javas = set(), set()
        for k in range(1, blocks + 1):
            tot = o / f"race-{build}-{jdk}-b{k}.totals"
            out = o / f"race-{build}-{jdk}-b{k}.out"
            if not tot.exists():
                problems.append(f"missing totals {tot.name}")
                continue
            text = out.read_text(errors="replace")
            head = re.search(r"^engine=(.*?) build=(\S+) java=(\S+) cpus=(\d+) maxHeapMB=(\d+)", text, re.M)
            if not head:
                problems.append(f"no identity line in {out.name}")
                continue
            engines.add(head.group(2).split("/")[0])
            javas.add(head.group(3))
            if not head.group(2).startswith(shas[build]):
                problems.append(f"{out.name}: engine build {head.group(2)} is not {shas[build]}")
            if not head.group(3).startswith(jdk + "."):
                problems.append(f"{out.name}: java {head.group(3)} is not {jdk}")
            if head.group(4) != "2":
                problems.append(f"{out.name}: cpus={head.group(4)}")
            t = tot.read_text()
            first = t.splitlines()[0]
            for key in ("scenarios", "scenariosWithMiss", "scenariosWithAnyProblem", "misses", "notFirst", "absent", "searchExceptions",
                        "insertFailures", "finalSweepMisses", "countMismatch", "dropErrors", "hung", "elapsedSec"):
                m = re.search(rf"(?<![A-Za-z]){key}=(\d+)", first)
                if not m:
                    problems.append(f"{tot.name}: no {key}")
                    continue
                c[key] += int(m.group(1))
            for name, n in re.findall(r"(\w+)=(\d+)", (re.search(r"searchExceptions=\d+ \{(.*?)\}", first) or [None, ""])[1]):
                kinds[name] = kinds.get(name, 0) + int(n)
            m = re.search(r"\(transient\)=(\d+).*?\(persistent\)=(\d+)", t)
            if m:
                c["transient"] += int(m.group(1))
                c["persistent"] += int(m.group(2))
            c["recovered"] += len(re.findall(r"Recovered \d+ vectors from in-memory", text))
            c["unreachable"] += len(re.findall(r"Graph build left \d+", text))
            c["blocks"] += 1
        if c["scenarios"] != blocks * scen:
            problems.append(f"{build} JDK {jdk}: {c['scenarios']} scenarios, expected {blocks * scen}")
        c["committedInserts"] = c["scenarios"] * 200 - c["insertFailures"]
        cells[f"{build}-{jdk}"] = dict(c, exceptionKinds=kinds, engines=sorted(engines), javas=sorted(javas))

det = {}
for cls in ("PhaseSplitRepro", "PhaseWindowSearchRepro"):
    for build in ("base", "head"):
        for jdk in ("21", "25"):
            f = o / f"det-{cls}-{build}-{jdk}.out"
            line = next((l for l in f.read_text(errors="replace").splitlines() if l.startswith("TOTALS ")), None) if f.exists() else None
            if line is None:
                problems.append(f"no TOTALS in {f.name}")
                continue
            det[f"{cls}-{build}-{jdk}"] = {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", line)}

label = {"base": "main `" + shas["base"][:10] + "` (merge base)", "head": "PR head `" + shas["head"][:10] + "`"}
print("## Repro.java (4 writers x 50 inserts, 300 base vectors, one transaction per insert, search for the committed vector right after each commit)")
print()
print("| engine | JDK | scenarios | committed inserts | scenarios with a miss | inserts missed | search exceptions | still missing after all writers ended |")
print("| --- | --- | --- | --- | --- | --- | --- | --- |")
for build in ("base", "head"):
    for jdk in ("21", "25"):
        c = cells[f"{build}-{jdk}"]
        ver = ", ".join(c["javas"]) or "?"
        kinds = ", ".join(f"{k} {v}" for k, v in sorted(c["exceptionKinds"].items()))
        print(f"| {label[build]} | {ver} | {c['scenarios']} | {c['committedInserts']:,} | {c['scenariosWithMiss']} | {c['misses']} | "
              f"{c['searchExceptions']}{' (' + kinds + ')' if kinds else ''} | {c['finalSweepMisses']} |")
print()
print("## Per cell, other counters")
print()
print("| engine | JDK | scenarios with any problem | insert failures | count mismatches | drop errors | hung | re-search found / still missing | `Recovered N vectors` lines | `Graph build left N unreachable` lines | elapsed s |")
print("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
for build in ("base", "head"):
    for jdk in ("21", "25"):
        c = cells[f"{build}-{jdk}"]
        print(f"| {build} | {jdk} | {c['scenariosWithAnyProblem']} | {c['insertFailures']} | {c['countMismatch']} | {c['dropErrors']} | {c['hung']} | "
              f"{c['transient']} / {c['persistent']} | {c['recovered']} | {c['unreachable']} | {c['elapsedSec']} |")
print()
print("## PhaseSplitRepro (a graph rebuild between the two commit phases; 5 rounds)")
print()
print("| engine | JDK | rounds with the committed vector missing after the commit |")
print("| --- | --- | --- |")
for build in ("base", "head"):
    for jdk in ("21", "25"):
        d = det.get(f"PhaseSplitRepro-{build}-{jdk}")
        print(f"| {label[build]} | {jdk} | {('%d of %d' % (d['missed'], d['rounds'])) if d else 'no result'} |")
print()
print("## PhaseWindowSearchRepro (a search on another thread between the two commit phases; 5 rounds)")
print()
print("| engine | JDK | the search returned the in-flight RID | a returned RID failed to load | search threw | search blocked | record missing after the commit |")
print("| --- | --- | --- | --- | --- | --- | --- |")
for build in ("base", "head"):
    for jdk in ("21", "25"):
        d = det.get(f"PhaseWindowSearchRepro-{build}-{jdk}")
        if d:
            r = d["rounds"]
            print(f"| {label[build]} | {jdk} | {d['inFlightRidAnswered']} of {r} | {d['loadFailed']} of {r} | {d['searchThrew']} of {r} | "
                  f"{d['searchBlocked']} of {r} | {d['missedAfterCommit']} of {r} |")
        else:
            print(f"| {label[build]} | {jdk} | no result | | | | |")
print()
(o / "summary.json").write_text(json.dumps({"cells": cells, "deterministic": det, "problems": problems}, indent=1))
print("PROBLEMS: " + ("none" if not problems else "; ".join(problems)))
sys.exit(1 if problems else 0)
