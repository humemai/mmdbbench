# REMOVE WHEN: the vector-paths-20261028 study (README.md here) is reported or dropped. Sourced by prep.sh, run_one.sh, run_ab.sh, smoke.sh. Needs $H = this folder.
# ENGINE: the jars of the RELEASED 26.11.1 engine a3a5d12457 (jars-a3a5d12457, the PyPI arcadedb-jvm 26.11.1 wheel's jar set; RE-PINNED 2026-11-06 [repin-pair 2f28a328be-a3a5d12457], README amendment; before that main 313f23e234, RE-PINNED 2026-10-30 09:09 KST from 9b171025bb, README amendment: the #10964 merge; contains #10975, which changed the shared vector search and build code, and everything 9b171025bb had)
FULL_SHA=a3a5d124572608412aa187f9c4b290e071699473
JARS=${JARS:-$HOME/build-scratch/jars-a3a5d12457/arcadedb-lib}
IMG=${IMG:-eclipse-temurin:25-jdk}                      # JDK 25 (the laptop's JDK); javac runs inside the container, the host has none
DATA=${DATA:-$HOME/build-scratch/vector-quant-screen/data/sift128-100000}   # base.npy, q.npy, meta.json (EUCLIDEAN)
BASE=${BASE:-$HOME/build-scratch/vector-paths-20261028-a3a5d12457}  # disk, not /tmp; NEW dir at the re-pin: the c3af6d9028 prep database (old float format) stays in ../vector-paths-20261028 untouched, prep.sh refuses a finished prep
PREP=${PREP:-$BASE/prep}                                 # PREP/db (read-only opened by every run), truth.bin, prep.txt, db.pins
CLS=${CLS:-$BASE/classes}                                # PathsBench*.class compiled once by prep.sh
# One JVM flag set for every shape (the comparison is between entry points, never between JVM settings). Compact headers: the laptop measurements run JDK 25 with them.
JVMFLAGS=${JVMFLAGS:--Xms1g -Xmx2g -XX:+UseCompactObjectHeaders}
EF=${EF:-100}          # efSearch of the shapes that expose it (java-api, java-allow, sql-plain, sql-filter)
NQ=${NQ:-1000}         # timed queries per run (rows 0..999 of q.npy)
WARM=${WARM:-1000}     # warm-up queries per run at most (never timed), and at most WARMS seconds
WARMS=${WARMS:-6}
UNITS="none t500 t100 t10 t1"   # none = unfiltered; tN = grp < N kept (50 / 10 / 1 / 0.1 %)
shapes_of() { case $1 in none) echo "java-api java-api-default sql-plain cypher-search cypher-querynodes";; t*) echo "java-allow sql-filter cypher-search-where";; esac; }
# A/A (README "Study standard (DECISIONS #240)", 2026-11-06): ONE extra run per unit and round, the SAME path as the unit's reference shape (java-api in `none`, java-allow in tN), named <shape>-z; run_one.sh strips the -z (the JVM runs the plain shape), so the pair (reference, <shape>-z) of a unit-round is an A/A.
zshape_of() { case $1 in none) echo "java-api-z";; t*) echo "java-allow-z";; esac; }
shapes_all_of() { echo "$(shapes_of "$1") $(zshape_of "$1")"; }   # run_ab.sh and smoke.sh run these; prep.sh does not need them
tval() { case $1 in none) echo 0;; t*) echo "${1#t}";; esac; }
