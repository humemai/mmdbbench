# REMOVE WHEN: the agent-memory-20261028 study (README.md here) is reported or dropped. Sourced by prep.sh, run_one.sh, run_ab.sh, smoke.sh. Needs $H = this folder.
# ENGINE = RE-PINNED 2026-10-29 (OPEN-ITEMS #90): the arcadedb-jvm wheel 26.11.1.dev0 (py3-none-manylinux_2_28, `import arcadedb`) built locally from ArcadeData/arcadedb-python main 4d012f3114 with engine e353330c5c (#10904 fixed-width floats, PQ codebook reuse, #10920);
# the retired `arcadedb-embedded==26.10.2.post1` is gone. Python 3.12, through `uv run --no-project --with <wheel file> ... python -I` (never pip, uv pip, uv venv, bare python3). SHA256SUMS pins the wheel file.
WHEEL=26.11.1.dev0
WHEELFILE=${WHEELFILE:-$HOME/build-scratch/merged-wheels-4d012f3114/jvm-e353330c5c/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl}
ENGINE_BUILD=e353330c5c   # the build number in SQL `SELECT version()` (= com.arcadedb.Constants.getVersion(), same call on both packages) must start with this (am.py checks it)
# PKG (amendment 2026-10-30): the study runs on BOTH Python packages, same API, `import arcadedb`: the JVM package arcadedb-jvm (file arcadedb_jvm-*.whl, the default WHEELFILE) and the native package arcadedb (file arcadedb-*.whl, GraalVM native image, built locally by
# $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/native-opt-ab-laptop-20261025/build/native-e353330c5c/03-wheel.sh from the SAME engine e353330c5c; pass it as WHEELFILE=...). am.py fails unless the package that imports is the one AM_PKG names. One prep ($PREP) serves both: same engine, same on-disk format.
[ -s "$WHEELFILE" ] || { echo "env.sh: wheel file missing: $WHEELFILE" >&2; return 1 2>/dev/null || exit 1; }
case $(basename "$WHEELFILE") in arcadedb_jvm-*) PKG=jvm;; arcadedb-*) PKG=native;; *) echo "env.sh: cannot tell the package kind (jvm|native) of $WHEELFILE" >&2; return 1 2>/dev/null || exit 1;; esac
PY=${PY:-3.12}
UVFLAGS=${UVFLAGS---offline}      # timed runs are offline: the uv cache must hold the wheel (prep.sh runs once online, UVFLAGS="" there)
UVRUN=(uv run --no-project); [ -n "$UVFLAGS" ] && UVRUN+=($UVFLAGS); UVRUN+=(--python "$PY" --with "$WHEELFILE" --with numpy python -I)
BASE=${BASE:-$HOME/build-scratch/agent-memory-20261029}   # disk, not /tmp. NEW directory at the re-pin: the 20261028 prep was built by an older engine (float format changed in #10904) and must not be reused
PREP=${PREP:-$BASE/prep}                                  # PREP/data (insert stream, query set, plan, truth pieces), PREP/db/<unit>-<variant> (prebuilt, never opened by a timed run, copied per run)
WORK=${WORK:-$BASE/work}                                  # per-run database copy, deleted after the run
DATA768=${DATA768:-$HOME/build-scratch/vector-quant-screen/data/dbpedia-openai3-768-100000}      # base.npy (100000 x 768, COSINE, unit norm), q.npy (1000 held-out queries)
DATA1536M=${DATA1536M:-$HOME/build-scratch/vector-quant-screen/data/dbpedia-openai3-1536-1000000}  # base.npy (999000 x 1536): the source of the insert stream (rows 100000.., never preloaded)
export AM_DATA768=$DATA768 AM_DATA1536M=$DATA1536M AM_PKG=$PKG
export AM_WALLCAP=${AM_WALLCAP:-3600} AM_QPT=${AM_QPT:-4} AM_EF=${AM_EF:-100} AM_POLL=${AM_POLL:-10} AM_HEAP=${AM_HEAP:-4g} AM_WHEEL=$WHEEL AM_ENGINE_BUILD=$ENGINE_BUILD AM_INSBASE=100000
UNITS="n10000 n100000"        # unit = N0 preloaded vectors
# arms of a unit (A = default is always first). n100000 omits the two negative controls (par1, mbr-low) to bound the run time; they run at n10000.
# ARMS_ONLY (amendment 2026-10-30, second): a comma list that replaces the arms of EVERY unit (e.g. ARMS_ONLY=default,java-default for the engine-API pairing runs; prep.sh and run_ab.sh then build and run only what that list needs).
# `java-default` is the engine-API arm (AgentMemoryJava.java through run_java.sh, in a container): same prebuilt database variant (def) and same workload as `default`, no Python, no bindings.
arms_of() { if [ -n "${ARMS_ONLY:-}" ]; then echo "${ARMS_ONLY//,/ }"; return; fi; case $1 in n100000) echo "default par2 mbr-high ratio-low explicit";; *) echo "default par1 par2 mbr-low mbr-high ratio-low explicit";; esac; }
turns_of() { case $1 in n100000) echo 24000;; n10000) echo 3000;; n2000) echo "${SMOKE_T:-1000}";; *) echo 3000;; esac; }   # T: the default effective threshold is 0.2 x N0 (20000 / 2000 / 400 mutations)
ext_of() { case $1 in n100000) echo 16000;; n10000) echo 6000;; *) echo 1000;; esac; }                                       # extra turns allowed while a rebuild is still running at turn T
variant_of() { case $1 in mbr-low) echo low;; mbr-high) echo high;; explicit) echo inf;; *) echo def;; esac; }              # prebuilt database variant of an arm
mbr_of() { case $1 in def) echo 0;; low) echo $(( $2 / 20 ));; high) echo $(( 2 * $2 / 5 ));; inf) echo 1000000000;; esac; }  # mutationsBeforeRebuild written at CREATE INDEX (0 = engine default)
variants_of() { local a; for a in $(arms_of "$1"); do variant_of "$a"; done | sort -u; }
