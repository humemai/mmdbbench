"""make_result.py MAIN_DIR CONTROL_DIR REPRO_JAVA: writes result-409.md and upstream-draft-12087.md beside MAIN_DIR, every figure from summary.json."""
import json
import sys
from pathlib import Path

main, ctl, java = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
m = json.loads((main / "summary.json").read_text())
c = json.loads((ctl / "summary.json").read_text())
assert not m["problems"] and not c["problems"], (m["problems"], c["problems"])
cells = dict(m["cells"], **c["cells"])
det = dict(m["deterministic"], **c["deterministic"])
ENG = [("rel", "release 26.11.1 (`a3a5d12457`)"), ("base", "`main` at `7298640353`, without the pull request"), ("head", "pull request head `3d6fb7ccad`")]
JDKS = ("21", "25")


def same(cls, eng, key):
    a, b = (det[f"{cls}-{eng}-{j}"] for j in JDKS)
    assert a["rounds"] == b["rounds"] == 5
    return f"{a[key]} of 5" if a[key] == b[key] else f"{a[key]} of 5 (JDK 21), {b[key]} of 5 (JDK 25)"


def tot(eng, key):
    return sum(cells[f"{eng}-{j}"][key] for j in JDKS)


def exc(eng):
    kinds = {}
    for j in JDKS:
        for k, v in cells[f"{eng}-{j}"]["exceptionKinds"].items():
            kinds[k] = kinds.get(k, 0) + v
    assert set(kinds) <= {"RecordNotFoundException"}, kinds
    return tot(eng, "searchExceptions")


for e in ("base", "head"):
    for j in JDKS:
        d = det[f"PhaseWindowSearchRepro-{e}-{j}"]
        assert d["searchThrew"] == 0 and d["missedAfterCommit"] == 0 and d["inFlightRidAnswered"] == d["loadFailed"]
n_scen = {e: tot(e, "scenarios") for e, _ in ENG}
n_ins = {e: tot(e, "committedInserts") for e, _ in ENG}
assert len(set(n_scen.values())) == 1 and len(set(n_ins.values())) == 1
N, I = n_scen["base"], n_ins["base"]
missed = {e: tot(e, "misses") for e, _ in ENG}
threw = {e: exc(e) for e, _ in ENG}
assert missed["head"] == 0 and threw["head"] == 0 and missed["base"] == 0 and threw["base"] > 0

assert tot("rel", "finalSweepMisses") == 0
if missed["rel"] > 0:
    rel_random = f"On the same laptop, in the same {N:,} scenarios, 26.11.1 did not find {missed['rel']} vectors in the search right after their commit (all were found once the writers had ended); `main` missed none."
else:
    rel_random = (f"The 26.11.1 release lost no committed vector in the same {N:,} scenarios on this laptop either, so for that symptom only the fixed-order "
                  "repro below tells the engines apart.")

L = []
L.append("The new head of ArcadeData/arcadedb#12087 (`3d6fb7ccad`) closes what is left of this race. A build of `main` without it, which already has ArcadeData/arcadedb#11969, "
         "no longer misses the committed vector in my repros, but a search can still be handed a record whose commit is not finished, and loading it fails with "
         "`RecordNotFoundException`. So I keep the rerun of #463. No action is needed.")
L.append("")
L.append("**Fixed order, no race to win** (one commit split by hand between its two phases, 5 rounds, the same result on JDK 21 and JDK 25 unless the cell says otherwise):")
L.append("")
L.append("| engine | a graph rebuild runs between the phases: committed vector missing afterwards | a search runs between the phases: it returns the unfinished record, which fails to load | a search runs between the phases: committed vector missing afterwards |")
L.append("| --- | --- | --- | --- |")
for e, label in ENG:
    L.append(f"| {label} | {same('PhaseSplitRepro', e, 'missed')} | {same('PhaseWindowSearchRepro', e, 'loadFailed')} | {same('PhaseWindowSearchRepro', e, 'missedAfterCommit')} |")
L.append("")
blocked = {e: same('PhaseWindowSearchRepro', e, 'searchBlocked') for e, _ in ENG}
assert blocked["base"] == blocked["head"] == "0 of 5"
if blocked["rel"] != "0 of 5":
    L.append(f"On 26.11.1 the search between the phases did not answer while the commit was open (still running after my 30 second wait in {blocked['rel']} rounds); on the other two engines it answered at once.")
    L.append("")
L.append(f"**With the race** (4 writers, each searches for its vector right after its commit; JDK 21 and 25 together, {N:,} scenarios and {I:,} committed inserts per engine):")
L.append("")
L.append("| engine | committed vectors not found | searches that threw `RecordNotFoundException` |")
L.append("| --- | ---: | ---: |")
for e, label in ENG:
    L.append(f"| {label} | {missed[e]} | {threw[e]} |")
L.append("")
L.append(rel_random + f" On `main`, each of the {threw['base']} failed searches started after its own commit had returned, and its vector was in the database, so the record that failed to load is another one, "
         "which I read as another writer's commit in flight.")
L.append("")
L.append("What I infer for the bindings: with an engine cut from `main` as it was on 2026-11-25, the `N of M committed vectors were not found` failure of "
         "`tests/test_vector_read_your_writes.py` should be gone, and the `Record #n:n not found` and `Vector search failed` failures can still happen until that pull request is merged. "
         "It is still open. I will run this again on the first `main` build that contains it.")
L.append("")
L.append("<details>")
L.append("<summary>Method, per-JDK counts, and the new repro</summary>")
L.append("")
L.append("My laptop (Core Ultra X9 388H), two E cores, the JVM sees 2 cpus, nice 0, Temurin 21.0.12 and 25.0.5, `-Xmx3g`. The engine jars of `7298640353` and `3d6fb7ccad` "
         "were built with `./mvnw -pl engine -am -Dmaven.test.skip=true package` on Temurin 21.0.12; `7298640353` is the merge base of the pull request, so the two builds differ only by its changes. "
         "Those two ran interleaved in 10 blocks of 50 scenarios per JDK. The 26.11.1 row is a control that I added after reading the first two, with the same programs and sizes "
         "on the published 26.11.1 jars. `Repro.java` and `PhaseSplitRepro.java` are the ones I posted earlier. These counts are not comparable with my earlier ones from another machine under load. "
         f"The 26.11.1 scenarios took about {tot('rel', 'elapsedSec') / tot('base', 'elapsedSec'):.0f} times as long as those on `main`, so read the race table as yes or no, not as rates.")
L.append("")
L.append("| engine | JDK | scenarios | scenarios with a failed search | committed vectors not found | search exceptions |")
L.append("| --- | --- | ---: | ---: | ---: | ---: |")
for e, label in ENG:
    for j in JDKS:
        x = cells[f"{e}-{j}"]
        L.append(f"| {label} | {', '.join(x['javas'])} | {x['scenarios']} | {x['scenariosWithMiss']} | {x['misses']} | {x['searchExceptions']} |")
L.append("")
L.append("`PhaseWindowSearchRepro.java`:")
L.append("")
L.append("```java")
L.append(java.read_text().rstrip("\n"))
L.append("```")
L.append("")
L.append("</details>")
(main.parent / "result-409.md").write_text("\n".join(L) + "\n")

U = []
U.append("Thank you for the update. I ran my reproductions on the new head `3d6fb7ccad` and on its merge base `7298640353`, both built with the engine module only, on Temurin 21.0.12 and 25.0.5 with 2 cpus.")
U.append("")
U.append("| build | search between `commit1stPhase` and `commit2ndPhase` returns the in-flight record (5 rounds per JDK) | " + f"searches that threw `RecordNotFoundException` in {N:,} scenarios of 4 concurrent writers |")
U.append("| --- | --- | ---: |")
for e, label in (("base", "`7298640353` (without this change)"), ("head", "`3d6fb7ccad` (this head)")):
    U.append(f"| {label} | {same('PhaseWindowSearchRepro', e, 'inFlightRidAnswered')} | {threw[e]} |")
U.append("")
U.append(f"Neither build missed a committed vector ({I:,} committed inserts each), and the fixed-order rebuild repro found the vector in every round on both. "
         "So on this head I see the in-flight search fixed, and nothing new. The program for the first column is in https://github.com/ArcadeData/arcadedb-python/issues/409.")
(main.parent / "upstream-draft-12087.md").write_text("\n".join(U) + "\n")
print("written")
