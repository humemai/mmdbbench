"""gen_amend.py: writes repin-amend/<study>.md, the README amendments of the 26.11.1 re-pin wave (2026-11-06). Run: uv run --no-project python -I gen_amend.py
Placeholders <DATE> <NS> <NT> <JS> <JT> <PAIR> <NATIVE> <JVM> are filled by tools/repin_pair.sh; the token [repin-pair 2f28a328be-a3a5d12457] makes --apply idempotent."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
TOKEN = "[repin-pair 2f28a328be-a3a5d12457]"
ENG = "a3a5d124572608412aa187f9c4b290e071699473"
PYF = "2f28a328beb496426a4a23081fa960d83b438648"

COMMON = (
    "**Amendment <DATE> " + TOKEN + " (written before any run of `OUT={out}` on the release pair; rule, arms, units, figures, caps and the estimate model are unchanged).** "
    "Re-pinned to the RELEASED 26.11.1 pair (OPEN-ITEMS 113 and 1; TRIAGE-held-studies-20261104.md): native `arcadedb` 26.11.1 from PyPI, sha256 `<NS>`, tree `<NT>`, file `<NATIVE>`; "
    "JVM `arcadedb-jvm` 26.11.1 from PyPI, sha256 `<JS>`, tree `<JT>`, file `<JVM>`; bindings ArcadeData/arcadedb-python tag 26.11.1 (" + PYF + "), "
    "engine buildNumber " + ENG + " in both (read from libarcadedb.so and from the engine jar of the JVM wheel, equal; pair directory `<PAIR>`, release-pair.sh in repros/matched-pair-release-26111-20261106). "
    "Before: {before}. {specific} "
    "Old dry runs belong to the earlier pin ({archive}); a new dry run on these wheels, with every arm on its own wheel tree, must pass before the skip marker is removed. "
    "Claims this output may support: {claims} "
    "Not claimed: that it corrects or explains any output of the earlier pin; no figure of it is pooled with an output of another pin."
)

S = {
    "exact-vs-graph-agent-memory-20261101": dict(
        out="ab-native and OUT=ab-jvm",
        before="the dev pair dd45b53947 + e353330c5c (26.11.1.dev0 files from the build tree)",
        specific=(
            "`release.sh` now requires `engine_build a3a5d12457` (was e353330c5c). BASE moves to `~/build-scratch/exact-vs-graph-20261106-rel`, so the prep (data copies and the `inf` databases) is rebuilt on the release JVM wheel instead of reusing "
            "databases written by engine e353330c5c; the queue lines pass `WHEELFILE=` of the release wheels. The arms, the 0.75 us/row probe and the rule stay as written."
        ),
        archive="dry-native, dry-jvm and probe are rewritten by dry.sh as before",
        claims="where the LSM_VECTOR graph pays against the exact scan for agent memory, per the rule above, native first (the default install), the JVM verdict per package and never pooled.",
    ),
    "wrapper-vs-dsl-load-ab-laptop-20261026": dict(
        out="ab",
        before="the 4d012f3114 + e353330c5c pair (CI wheels, 26.11.1.dev0)",
        specific="Since that pin #232, #240 and #224 changed the insert_many and GraphBatch glue, so the figures describe the release code. BASE moves to `~/build-scratch/wrapper-vs-dsl-load-ab-pair-release-26.11.1` (the earlier private wheel copies stay).",
        archive="dry, dry.log and dry_report.out moved to dry-pair-4d012f3114/",
        claims="whether insert_many and GraphBatch beat the DSL statements (INSERT CONTENT, UNWIND CREATE, CREATE EDGE) per shape and package, per the rule above.",
    ),
    "concurrency-oltp-ab-laptop-20261026": dict(
        out="ab",
        before="the 4d012f3114 + e353330c5c pair (CI wheels, native engine 26.10.2 against JVM engine 26.11.1-SNAPSHOT, the confound the README names)",
        specific="The release pair removes that confound: both packages carry the same engine build. BASE moves to `~/build-scratch/concurrency-oltp-ab-pair-release-26.11.1`.",
        archive="dry, dry.log and dry_report.out moved to dry-pair-4d012f3114/",
        claims="whether the JVM wheel wins at 2 and 4 threads (p50 and p99) against the native wheel on the same engine, per the rule above.",
    ),
    "result-transport-ab-laptop-20261026": dict(
        out="ab2",
        before="the dev pair dd45b53947 + e353330c5c (the amendment [repin-pair dd45b53947-e353330c5c] above was written for that pin; no run of `ab2` ever started on it, so nothing measured there is superseded)",
        specific=(
            "`OUT=ab2` still runs the seven paths that ended WEAK at the cap of `ab`: `RT_PATHS=to_columns,to_polars,to_dataframe,to_arrow,to_json_list,iter_json_batches,first`, carried on the queue line and never changed on resume. "
            "BASE moves to `~/build-scratch/result-transport-ab-pair-release-26.11.1` and its templates are rebuilt by `prebuild.sh` (queue line `rel-prebuild-result-transport`). Mixed pins stay as stated in the earlier amendment: `ab` (old pair) is WEAK and nothing from it is reported."
        ),
        archive="dry and dry.qb.out moved to dry-pair-dd45b53947/",
        claims="the read-side rows for the seven paths on the release wheels, per the rule above.",
    ),
    "reopen-first-query-ab-laptop-20261026": dict(
        out="ab",
        before="the 4d012f3114 + e353330c5c pair (CI wheels, 26.11.1.dev0)",
        specific="Since that pin the lazy vector graph build changed (#11125, #11130), which the first-vector-query rows measure. BASE moves to `~/build-scratch/reopen-first-query-ab-pair-release-26.11.1`.",
        archive="dry, dry.log and dry_report.out moved to dry-pair-4d012f3114/",
        claims="native against JVM cold start, first query and first vector query, per the rule above, with the heap floor for backlog M-01.",
    ),
    "vector-wheels-ab-laptop-20261026": dict(
        out="ab2",
        before="the dev pair dd45b53947 + e353330c5c (the amendment [repin-pair dd45b53947-e353330c5c] above was written for that pin; no run of `ab2` started on it)",
        specific=(
            "The provider environment of `run_one.sh` is unchanged and still correct on the release native wheel (it ships libjvector-x86_64.so, Highway is the unset default since #154): arms A and Z force `ARCADEDB_VECTOR_PROVIDER=default` (scalar), H sets `native` (Highway), B is the JVM wheel. "
            "The `provider` INFO line of every dry-run arm must show that before the skip marker goes. BASE moves to `~/build-scratch/vector-wheels-ab-pair-release-26.11.1`."
        ),
        archive="dry, dry.log and dry-full moved to dry-pair-dd45b53947/",
        claims="the vector rows of the which-package table for the release wheels (H against B is the row a user sees) and the Highway-over-scalar gain (H against A), per the rule above.",
    ),
    "cypher-vs-sql-ab-laptop-20261026": dict(
        out="ab",
        before="the 4d012f3114 + e353330c5c pair (CI wheels, 26.11.1.dev0)",
        specific="This study runs last of the re-pin wave (OPEN-ITEMS 123: SQL stays working, no effort goes into SQL speed); the engine side of the shapes is identical across the wheels. BASE moves to `~/build-scratch/cypher-vs-sql-ab-pair-release-26.11.1`.",
        archive="dry, dry.log and dry_report.out moved to dry-pair-4d012f3114/",
        claims="SQL against openCypher per shape and package, and which Cypher outliers deserve an upstream performance issue, per the rule above.",
    ),
}

os.makedirs(os.path.join(HERE, "repin-amend"), exist_ok=True)
for study, v in S.items():
    text = COMMON.format(**v)
    assert TOKEN in text and "{" not in text.replace("<", "").replace(">", ""), study
    with open(os.path.join(HERE, "repin-amend", study + ".md"), "w") as f:
        f.write(text + "\n")
    print("wrote", study)
