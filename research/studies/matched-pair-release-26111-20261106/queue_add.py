"""queue_add.py (2026-11-06): inserts the re-pin wave lines into MEASURE-QUEUE.txt atomically (FILE.new, mode copied, mv; the final newline is kept).
Light group (JOB_MEM_GB below 8) goes right before the line `fourarm-dry-finals`; the group that waits for the heavy lane goes right after it, so nothing sits behind the
`after=timed-deciding` lines further down. Every study line waits for $P/applied/<tag>.done, which is created after `wave.sh --apply` for that study. Idempotent: skips when release-pair-verify is present."""
import os, subprocess, sys

B = "$REPOS/humemai/arcadedb-embedded-python/.notes/bench"
Q = f"{B}/MEASURE-QUEUE.txt"
D = f"{B}/repros/matched-pair-release-26111-20261106"
R = f"{B}/repros"
AP = "$BUILD_SCRATCH/merged-wheels-pair-release-26.11.1/applied"
EVG = f"{R}/exact-vs-graph-agent-memory-20261101"
RT_PATHS = "to_columns,to_polars,to_dataframe,to_arrow,to_json_list,iter_json_batches,first"


def gated(study, tag, name, meas, need, mem, cpus, cmd, extra=""):
    return f"{name} | {meas} | {need} | {mem} | {cpus} | cd {R}/{study} && {cmd}{extra} | after=any:{AP}/{tag}.done"


light = [
    "# P1/P2 2026-11-06 (re-pin wave to the RELEASED 26.11.1 pair, OPEN-ITEMS 113 and 1; scripts in repros/matched-pair-release-26111-20261106): verify the PyPI wheel pair (native_info, the repo's smoke_wheel.py, wheel-vs-source, JVM smoke) and write 04.done, 06.done, 07.done of the pair directory. Light, cores 14,15. wave.sh --apply needs these markers.",
    f"release-pair-verify | 0 | 2 | 4 | 14,15 | bash {D}/release-pair.sh verify > $BUILD_SCRATCH/release-pair-verify.log 2>&1",
    "# P2 2026-11-06 re-pin wave, tier 1 first (TRIAGE-held-studies-20261104.md): exact-vs-graph-agent-memory prep on the release JVM wheel in the new BASE exact-vs-graph-20261106-rel (about 20 to 40 min, untimed), then its release.sh (dry run plus 12-turn probes, MEASURE 1, removes skip/...@ab-native and @ab-jvm per package that passes). Waits for wave.sh --apply of the study.",
    f"rel-prep-exact-graph | 0 | 6 | 6 | 8-13 | PREP_CPUS=8-13 bash {EVG}/prep.sh > {EVG}/logs/prep-rel.out 2>&1 | after=any:{AP}/exact-graph.done",
    f"rel-release-exact-graph | 1 | 6 | 7 | 14,15 | bash {EVG}/release.sh > {EVG}/logs/release-rel.out 2>&1 | after=any:{AP}/exact-graph.done",
    "# P2 2026-11-06 re-pin wave: wrapper-vs-dsl dry run on the release wheels (about 26 min); release_gated.py removes skip/...@ab when every arm prints CHECK ok.",
    gated("wrapper-vs-dsl-load-ab-laptop-20261026", "wrapper-vs-dsl", "rel-dry-wrapper-vs-dsl-load", 0, 4, 6, "14,15",
          "./dry.sh > dry.log 2>&1 && python3 -I ../../tools/release_gated.py wrapper-vs-dsl-load-ab-laptop-20261026"),
]
heavy = [
    "# P2 2026-11-06 re-pin wave, rest of tier 1 in TRIAGE order (concurrency-oltp, result-transport ab2 prebuild + dry run, reopen-first-query, vector-wheels ab2) and cypher-vs-sql last (OPEN-ITEMS 123). JOB_MEM_GB as declared for the same dry runs on the earlier pairs: the 8 GB and above lines wait for the heavy lane (03:00 KST, the user's rule until 2026-11-22). result-transport and vector-wheels do NOT remove their skip marker: read the dry report (and for vector-wheels dry-providers.txt), then remove it by hand.",
    gated("concurrency-oltp-ab-laptop-20261026", "concurrency-oltp", "rel-dry-concurrency-oltp", 0, 6, 9, "14,15",
          "./dry.sh > dry.log 2>&1 && python3 -I ../../tools/release_gated.py concurrency-oltp-ab-laptop-20261026"),
    gated("result-transport-ab-laptop-20261026", "result-transport", "rel-prebuild-result-transport", 0, 8, 10, "14,15", "bash prebuild.sh > prebuild-rel.out 2>&1"),
    gated("result-transport-ab-laptop-20261026", "result-transport", "rel-dry-result-transport", 0, 8, 10, "14,15",
          f"RT_PATHS={RT_PATHS} ./dry.sh > dry.qb.out 2>&1 && grep -a -q ALLDONE dry.qb.out"),
    gated("reopen-first-query-ab-laptop-20261026", "reopen-first-query", "rel-dry-reopen-first-query", 0, 4, 6, "14,15",
          "./dry.sh > dry.log 2>&1 && python3 -I ../../tools/release_gated.py reopen-first-query-ab-laptop-20261026"),
    gated("vector-wheels-ab-laptop-20261026", "vector-wheels", "rel-dry-vector-wheels", 0, 8, 12, "14,15",
          "./prep.sh > prep-rel.log 2>&1 && ./dry.sh > dry.log 2>&1 && grep -a -h '^INFO provider' dry/ab/*.txt > dry-providers.txt && grep -q 'env_vector_provider=default' dry-providers.txt && grep -q 'env_vector_provider=native' dry-providers.txt"),
    gated("cypher-vs-sql-ab-laptop-20261026", "cypher-vs-sql", "rel-dry-cypher-vs-sql", 0, 4, 6, "14,15",
          "./dry.sh > dry.log 2>&1 && python3 -I ../../tools/release_gated.py cypher-vs-sql-ab-laptop-20261026"),
]
for ln in light + heavy:
    if not ln.startswith("#"):
        assert ln.count(" | ") >= 5 and "\n" not in ln, ln[:80]
t = open(Q).read()
if "release-pair-verify |" in t:
    print("already present: nothing to do")
    sys.exit(0)
assert t.endswith("\n")
lines = t.split("\n")[:-1]
idx = [i for i, l in enumerate(lines) if l.startswith("fourarm-dry-finals |")]
assert len(idx) == 1, idx
i = idx[0]
new = lines[:i] + light + [lines[i]] + heavy + lines[i + 1:]
out = "\n".join(new) + "\n"
open(Q + ".new", "w").write(out)
subprocess.run(["chmod", f"--reference={Q}", Q + ".new"], check=True)
os.replace(Q + ".new", Q)
print(f"inserted {len(light)} light and {len(heavy)} later lines (comments included) around fourarm-dry-finals (line {i + 1})")
