"""queue_add2.py (2026-11-06): inserts the tier-2 and tier-3 re-pin lines into MEASURE-QUEUE.txt atomically (FILE.new, mode copied, mv; final newline kept), right after the tier-1
line `rel-dry-cypher-vs-sql`, in triage order. Every line waits for $AP/<tag>.done (created after the apply of that study). Lines with JOB_MEM_GB >= 8 wait for the heavy lane (03:00 KST,
until 2026-11-22) by the runner's own rule. NO line removes a skip marker except through tools/release_gated.py or the study's own gated release_ad.sh; the others are released by hand.
No `pins=` field on the engine-pinned lines: the 26.11.1 pin shows STALE-PIN since main moved 18 commits in index/lsm after the tag (the jars are the immutable release). Idempotent."""
import os, subprocess, sys

B = "$REPOS/humemai/arcadedb-embedded-python/.notes/bench"
Q = f"{B}/MEASURE-QUEUE.txt"
R = f"{B}/repros"
AP = "$BUILD_SCRATCH/merged-wheels-pair-release-26.11.1/applied"
JL = f"{R}/vector-quant-screen-20261025/java-layer"
L2 = f"{R}/vector-quant-screen-20261025/layer2"
E = "a3a5d12457"


def g(name, meas, need, mem, cpus, cmd, tag):
    return f"{name} | {meas} | {need} | {mem} | {cpus} | {cmd} | after=any:{AP}/{tag}.done"


def study(s, tag, name, need, mem, extra=None, gate=True, meas=0):
    cmd = f"cd {R}/{s} && ./dry.sh > dry.log 2>&1" + (f" && python3 -I ../../tools/release_gated.py {s}" if gate else "")
    return g(name, meas, need, mem, "14,15", cmd, tag)


lines = [
    "# P2 2026-11-06 re-pin wave, TIER 2 (TRIAGE-held-studies-20261104.md; OPEN-ITEMS 113 and 23), after the tier-1 lines above. Engine = the RELEASED 26.11.1 (jars-a3a5d12457 = the jar set of the PyPI arcadedb-jvm wheel). AD cells: dry run first (writes ad-dry-a3a5d12457.OK, its own class-load proof, then release_ad.sh frees build-ad-sift128-100k and build-ad-dbpedia-100k), then the two untimed preps (each frees its reopen-ad-* line once the dry run is OK). Heavy lane (JOB_MEM_GB 9). The 768-d and 256-d cells stay dropped.",
    g(f"ad-dry-{E}", 0, 8, 9, "14,15", f"cd {JL} && bash dry_ad.sh > {JL}/ad-dry-{E}.out 2>&1", "vq-ad"),
    g(f"ad-prep-sift128-{E}", 0, 8, 9, "14,15", f"cd {JL} && bash prep_ad_cell.sh sift128-100000 > {JL}/prep-ad-chain-{E}-sift128-100000.out 2>&1", "vq-ad"),
    g(f"ad-prep-dbpedia1536-{E}", 0, 8, 9, "14,15", f"cd {JL} && bash prep_ad_cell.sh dbpedia-openai3-1536-100000 > {JL}/prep-ad-chain-{E}-dbpedia-openai3-1536-100000.out 2>&1", "vq-ad"),
    "# P2 2026-11-06: quant layer 2 on the release wheels (native and JVM), untimed prep of the two decision cells (start_prep.sh wraps each cell in its own quiet_build; README amendment [repin-pair 2f28a328be-a3a5d12457]). The timed l2 lines stay behind their skip markers: read the prep results, then remove them by hand.",
    g("rel-prep-l2-sift128", 0, 5, 6, "8-13", f"cd {L2} && L2_ONLY='sift128-100000' HEAVY_CPUS=8-13 bash start_prep.sh > start_prep-rel-sift128.out 2>&1 && grep -q '^ALLDONE' prep-20261106-sift128-100000.out", "vq-layer2"),
    g("rel-prep-l2-dbpedia1536", 0, 8, 10, "8-13", f"cd {L2} && L2_ONLY='dbpedia-openai3-1536-100000' HEAVY_CPUS=8-13 bash start_prep.sh > start_prep-rel-dbpedia1536.out 2>&1 && grep -q '^ALLDONE' prep-20261106-dbpedia-openai3-1536-100000.out", "vq-layer2"),
    "# P2 2026-11-06: vector-paths prep on the release engine (new BASE ~/build-scratch/vector-paths-20261028-a3a5d12457; docker javac + 100k build + truth; heavy lane). It does NOT remove skip/vector-paths-20261028@ab: read prep.txt and db.pins first.",
    g("rel-prep-vector-paths", 1, 6, 8, "8-13", f"cd {R}/vector-paths-20261028 && PREP_CPUS=8-13 bash prep.sh 100000 1000 > prep-{E}.log 2>&1", "vector-paths"),
    "# P3 2026-11-06 re-pin wave, TIER 3 in triage order: durability-wal, index-types-read, bulk-update-delete (1M-doc template prebuild first), jvm-flags (arms A B Z, dry run only: no release_gated for it), then ingest-index-matrix last (dry run only). bindings-ab is NOT queued: blocked (see the handback). JOB_MEM_GB as declared on the earlier pins; 8 and above wait for the heavy lane.",
    study("durability-wal-ab-laptop-20261026", "durability-wal", "rel-dry-durability-wal", 6, 9),
    study("index-types-read-ab-laptop-20261026", "index-types-read", "rel-dry-index-types-read", 6, 8),
    g("rel-prebuild-bulk-update-delete", 0, 8, 10, "14,15", f"cd {R}/bulk-update-delete-ab-laptop-20261026 && bash prebuild.sh > prebuild-rel.log 2>&1", "bulk-update-delete"),
    study("bulk-update-delete-ab-laptop-20261026", "bulk-update-delete", "rel-dry-bulk-update-delete", 4, 6),
    g("rel-dry-jvm-flags", 0, 6, 8, "14,15", f"cd {R}/jvm-flags-ab-laptop-20261025 && ./dry.sh > dry-rel.qb.out 2>&1", "jvm-flags"),
    study("ingest-index-matrix-ab-laptop-20261026", "ingest-index-matrix", "rel-dry-ingest-index-matrix", 4, 4, gate=False),
]
for ln in lines:
    if not ln.startswith("#"):
        assert ln.count(" | ") >= 5 and "\n" not in ln, ln[:80]
t = open(Q).read()
if f"ad-dry-{E} |" in t:
    print("already present: nothing to do"); sys.exit(0)
assert t.endswith("\n")
ls = t.split("\n")[:-1]
idx = [i for i, l in enumerate(ls) if l.startswith("rel-dry-cypher-vs-sql |")]
assert len(idx) == 1, idx
i = idx[0]
out = "\n".join(ls[: i + 1] + lines + ls[i + 1 :]) + "\n"
open(Q + ".new", "w").write(out)
subprocess.run(["chmod", f"--reference={Q}", Q + ".new"], check=True)
os.replace(Q + ".new", Q)
print(f"inserted {len(lines)} lines (comments included) after rel-dry-cypher-vs-sql (line {i + 1})")
