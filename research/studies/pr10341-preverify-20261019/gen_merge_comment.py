# REMOVE WHEN: the merge verification of ArcadeData/arcadedb#10341 is posted.
import re, pathlib
P = pathlib.Path(__file__).resolve().parent; R = P.parent
H, M = "6905b6d6c4", "6d7e4400a3"
def rd(p): return (R / p).read_text(errors="replace")
S = "gav-stale-prop-20261019/out/%s-%s-%s.txt"; F = "gav-fuzz-20261019/out/"; AL = "gav-algo-fuzz-20261019/out/"
MODES = ("SYNCHRONOUS", "ASYNCHRONOUS", "none")
def wrong(sha): return {(j, m): len(re.findall("WRONG", rd(S % (sha, j, m)))) for j in (25, 21) for m in MODES}
wm, wh = wrong(M), wrong(H)
def per(d): return ", ".join("%s %s" % (m.lower(), "/".join(str(d[(j, m)]) for j in (25, 21))) for m in MODES)
def a(sha, j, m):
    t = rd(F + "A-%s-%s-%s-0-20.log" % (sha, j, m))
    g = re.search(r"wrong once READY: (\d+) of 20.*?not READY within 60 s: (\d+)", t)
    return g[1], g[2], str(len(re.findall("Cannot deliver a committed change", t)))
ks = [(25, "SYNCHRONOUS"), (21, "SYNCHRONOUS"), (25, "ASYNCHRONOUS")]
def col(sha, i): return "/".join(a(sha, *k)[i] for k in ks)
def light(sha, j, m): return re.search(r"slot reuse, light, target deleted same tx \| cntL cypher=(\d+)", rd(F + "GavLightDelete-%s-%s-%s.txt" % (sha, j, m)))[1]
def ctrl(sha, j, m):
    return [l.split("RESULT ", 1)[1] for l in rd(F + "GavLightDelete-%s-%s-%s.txt" % (sha, j, m)).splitlines() if "target deleted same tx" not in l and "cntL cypher" in l]
def degs(sha, j, m):
    t = rd(AL + "GavDegNeg-%s-%s-%s-0.txt" % (sha, j, m)); l = re.search(r"after commit algo.degree .*?\| cypher", t)[0]
    n = re.findall(r"\[\d+,(-?\d+),(-?\d+),(-?\d+)\]", l); return n
def v(sha): return sorted({"/".join(degs(sha, j, m)[2][1:]) for j in (25, 21) for m in MODES})
def v34(sha): return sorted({str(degs(sha, j, m)[:2]) for j in (25, 21) for m in MODES})
LM = [light(M, 25, "SYNCHRONOUS")]; LH = sorted({light(H, j, m) for j in (25, 21) for m in MODES})
ctrl_same = all(ctrl(H, j, m) == ctrl(M, 25, "none") for j in (25, 21) for m in MODES)
def fz(p):
    t = (P / p).read_text() if not p.startswith("..") else rd(p)
    return re.findall(r"SEED (\d+) DIVERGES", t), re.search(r"SUMMARY seeds=(\d+)", t)[1]
runs = {k: fz("fuzz-runs/fuzz-%s.txt" % k) for k in ("main-run1", "main-run2", "merge-run1", "merge-run2")}
def fs(k): d, n = runs[k]; return "%d of %s%s" % (len(d), n, " (seeds %s)" % ",".join(d) if d else "")
al = rd(AL + "%s-25-SYNCHRONOUS-1-40.txt" % H); alm = rd(AL + "%s-25-SYNCHRONOUS-1-40.txt" % M)
ad = lambda t: (re.findall(r"SEED (\d+) DIVERGES", t), re.search(r"SUMMARY seeds=(\d+) diverging=(\d+)(?:.*transient=(\d+))?", t))
adm, sam = ad(alm); adh, sah = ad(al)
fixed = (sum(wh.values()) == 0 and col(H, 0) == "0/0/0" and col(H, 1) == "0/0/0" and col(H, 2) == "0/0/0" and LH == ["0"] and v(H) == ["0/0"] and ctrl_same)
o = []
o.append("**Verified on the merge commit `%s`: #10335, #10338, #10339 and #10340 are fixed.**" % H if fixed else "**Verified on the merge commit `%s`: not all four are fixed, see below.**" % H)
o.append("")
o.append("Setup: CI-built jars of `%s` vs main `%s`, embedded, eclipse-temurin 25 `-XX:+UseCompactObjectHeaders` and 21." % (H, M))
o.append("- #10335 (removed property), WRONG rows per run (JDK 25/21): main %s, merge %s." % (per(wm), per(wh)))
o.append("- #10338 (commit right after CREATE), 20 repeats (JDK 25 sync / 21 sync / 25 async): wrong once READY main %s, merge %s; not READY within 60 s main %s, merge %s; `Cannot deliver` warnings main %s, merge %s." % (col(M, 0), col(H, 0), col(M, 1), col(H, 1), col(M, 2), col(H, 2)))
o.append("- #10339 (light edge, target deleted in the same tx), count after the commit (must be 0): main %s, merge %s in all six JDK and mode runs; the other controls %s." % (LM[0], "/".join(LH), "unchanged" if ctrl_same else "CHANGED"))
o.append("- #10340 (negative degree), v6 out/degree after the commit: main %s, merge %s in all six runs; v3 and v4 %s." % ("/".join(degs(M, 25, "SYNCHRONOUS")[2][1:]), "/".join(v(H)), "unchanged" if v34(H) == v34(M) else "CHANGED"))
o.append("- The `algo.*` view fuzz (seeds 1-40): main %d of %s seeds diverging, merge %d of %s." % (len(adm), sam[1], len(adh), sah[1]))
o.append("- On #10339: you are right, it is the deleted target that sits on the freed slot. `first`'s slot frees only at commit, so `x`, created in the same transaction, cannot take it, and `y`, created in the next one, does.")
o.append("")
o.append("Two leftovers our fuzzers still see, both seen on main before this PR too: (1) right after a commit that creates an edge to a vertex and deletes that vertex in the same transaction, a view-served `algo.wcc` / `algo.scc` / `algo.articleRank` can briefly return the deleted vertex; it clears by itself within 1.5 s and nothing is logged (seen on main earlier today; %s case on this merge over seeds 1-40); (2) the plain view fuzz over seeds 100-199 still diverges on a few seeds per run, different ones each time: on this merge %s and %s (main: %s and %s, part of which was #10339). I have not tied (2) to (1) or reduced either to a small reproduction yet; I will open an issue when I have one." % (sah[3] or "0", fs("merge-run1"), fs("merge-run2"), fs("main-run1"), fs("main-run2")))
(P / "merge-comment.md").write_text("\n".join(o) + "\n")
