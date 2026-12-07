# REMOVE WHEN: the fulltext-measure-20261107 study (README.md here) is reported or dropped. Sourced by build.sh, test.sh, fetch.sh and run_all.sh. WRITTEN 2026-11-07, NOT RUN.
H=${H:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}
BASE=${BASE:-$HOME/build-scratch/fulltext-measure-20261107}          # disk, never /tmp: class dirs, datasets, work databases, markers
DATA=${DATA:-$BASE/data}                                              # BEIR datasets, one folder per dataset (corpus.jsonl, queries.jsonl, qrels/test.tsv), filled by fetch.sh
DATASET_PINS=${DATASET_PINS:-$H/DATASET_PINS}                         # written ONCE by the first fetch (sha256 of the zips and of the extracted files); run_all.sh refuses to run while it holds TO BE PINNED
# ENGINE: the released 26.11.1 pair, engine commit a3a5d12457 (jars of the arcadedb-jvm 26.11.1 wheel; ~/build-scratch/jars-a3a5d12457/BUILD-INFO.txt). lucene-core, lucene-analysis-common and lucene-queryparser 10.5.2 are IN that lib directory: no download needed for the Lucene baseline.
JARS=${JARS:-$HOME/build-scratch/jars-a3a5d12457/arcadedb-lib}
ENGINE_JAR=$JARS/arcadedb-engine-26.11.1.jar
ENGINE_JAR_SHA=b88f8a7b0d5423df31a99e3c5ba4a416d935f01e32094f28dfac3f2c565318ac
ENGINE_BUILD=${ENGINE_BUILD:-a3a5d12457}
PG_JAR=$JARS/arcadedb-postgresw-26.11.1-shaded.jar                    # the PostgreSQL wire plugin, only for stage d
JDKBASE=${JDKBASE:-$HOME/build-scratch/exact-scan-micro-20261106}
JDKS_A=${JDKS_A:-"25"}                                                # latency is descriptive and runs on JDK 25 only
JDKS_B=${JDKS_B:-"25 21"}                                             # correctness runs on both JDKs (verify-on-both-jdks)
CPUS=${CPUS:-8-11}                                                    # untimed cores (CORES.md): every java and python process of a stage runs under taskset on these
jdkdir() { echo "$JDKBASE/jdk$1"; }
# class path: the engine jar first, then every other non-shaded jar of the release lib directory (Jackson, Lucene, the server jar are in it)
cp_of() { { echo "$ENGINE_JAR"; ls "$JARS"/*.jar | grep -v -e shaded -e 'arcadedb-engine-'; } | paste -sd: -; }
jflags_of() { # jflags_of JDK HEAP
  local f="--add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Djava.awt.headless=true --add-opens=java.base/java.util.concurrent.atomic=ALL-UNNAMED --add-opens=java.base/java.nio.channels.spi=ALL-UNNAMED --add-opens=java.base/java.lang=ALL-UNNAMED -Darcadedb.polyglotEngineEnabled=false -XX:+UseG1GC -Xmx$2"
  [ "$1" = 25 ] && f="$f --sun-misc-unsafe-memory-access=allow -XX:+UseCompactObjectHeaders"
  echo "$f"
}
# Python baselines: uv only, pinned.
TANTIVY_PIN=${TANTIVY_PIN:-0.27.0}                                    # PyPI latest on 2026-11-07, cp311-abi3 manylinux x86_64 wheel exists
PSYCOPG_PIN=${PSYCOPG_PIN:-3.3.8}                                     # PyPI latest on 2026-11-07
UVPY="uv run --no-project --with tantivy==$TANTIVY_PIN python -I"
UVPG="uv run --no-project --with psycopg[binary]==$PSYCOPG_PIN python -I"
# study sizes (README section 2)
DSETS=${DSETS:-"scifact nfcorpus fiqa"}
A_SIZES=${A_SIZES:-"10000 50000 full"}                                # sizes above the corpus size are skipped and logged (SciFact 5k and NFCorpus 3.6k have only "full")
A_PASSES=${A_PASSES:-5}
J_ANALYZERS=${J_ANALYZERS:-"std stop en"}                             # ArcadeDB and Lucene
P_ANALYZERS=${P_ANALYZERS:-"std en"}                                  # FTS5 and Tantivy
FRESH_REPS=${FRESH_REPS:-200}
FILLER=${FILLER:-5000}
CHURN_SEEDS=${CHURN_SEEDS:-"1 2 3 4 5"}
CHURN_N=${CHURN_N:-120}
HY_DOCS=${HY_DOCS:-20000}
HY_TOPICS=${HY_TOPICS:-50}
HY_Q=${HY_Q:-200}
HY_SEEDS=${HY_SEEDS:-"1 2 3"}
DIALECT_Q=${DIALECT_Q:-50}
PG_PORT=${PG_PORT:-25432}
PG_PW=${PG_PW:-ftm-local-only-1234}                                   # a throwaway password of a localhost server that lives for minutes; not a secret
