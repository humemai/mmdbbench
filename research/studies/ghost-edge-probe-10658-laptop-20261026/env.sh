# sourced by build.sh, run_ab.sh, run_one.sh, dry.sh. REMOVE WHEN: the ghost-edge-probe-10658-laptop study (README in this folder) is finished and its table is posted on ArcadeData/arcadedb#10658.
# ENGINE study (Java jars in docker, like 10704-fix-ab-laptop-20261025): A = upstream main 9b7cd9a5eb (probe present), B = the same commit with the probe skipped in a LOCAL THROWAWAY build (probe-off.patch), Z = A again.
REPO=$HOME/repos/humemai/arcadedb-embedded-python               # checkout of ArcadeData/arcadedb (remote `upstream`); worktrees under ~/build-scratch
MAIN_SHA=9b7cd9a5eb                                             # upstream/main on 2026-10-26 (CITATION.cff chore, 2026-10-25 09:29 -0700); its engine/src/main is that of d9faba8ca3
FULL_SHA=9b7cd9a5ebc52b8f0dfdf11b21cf2c22d7382050
WT_A=$HOME/build-scratch/wt-gp-9b7cd9a5eb                       # clean worktree at MAIN_SHA (arm A and Z)
WT_B=$HOME/build-scratch/wt-gp-9b7cd9a5eb-off                   # worktree at MAIN_SHA + probe-off.patch (arm B)
# Dependencies: the library dir of the CI build of d9faba8ca3 (same engine source as MAIN_SHA); only the engine jar is replaced per arm. Main's pom has 4 patch-level dependency bumps after d9faba8ca3
# (lz4-java 1.12.1, micrometer 1.17.2 and tracing 1.7.2, jboss-threads 3.11.1): they are NOT in the libraries, the same older jars are in all three arms.
TEMPLATE_LIB=${TEMPLATE_LIB:-$HOME/build-scratch/jars-d9faba8ca3/arcadedb-lib}
LIBROOT=$HOME/build-scratch/gp-lib
SW=$H/../regression-sweep-66e6cadca0-20261021                   # the laptop sweeps' own run1.sh (docker, javac + java, cores from $CORES)
RUN1=$H/run1.sh                                                   # local copy of the sweeps run1.sh (NIGHT_DRY clause), pinned in SHA256SUMS
PROG=$H/GhostProbe.java
NOISE=$HOME/build-scratch/laptop_noise.jsonl
WORK=${WORK:-$HOME/build-scratch/ghost-probe-10658/work}
# Workloads = graph shapes. Program args: <graph> <n> <out-degree> <warm_s> <time_s> (env overrides are for dry runs only).
AM_N=${AM_N:-100000}; DN_N=${DN_N:-30000}; WARM_S=${WARM_S:-3}; TIME_S=${TIME_S:-6}
args_of() { case $1 in am) echo "am $AM_N 5 $WARM_S $TIME_S";; dn) echo "dn $DN_N 40 $WARM_S $TIME_S";; esac; }
arms_of() { echo ABZ; }                                          # A reference, B probe off, Z = A again (A/A control)
lib_of_arm() { case $1 in B) echo "$LIBROOT/B/arcadedb-lib";; *) echo "$LIBROOT/A/arcadedb-lib";; esac; }   # A and Z share one library directory
JAVA_IMAGE_JDK=25                                               # eclipse-temurin:25-jdk, run1.sh adds -XX:+UseCompactObjectHeaders on 25; GC = JVM default (G1), -Xmx2g in a 3g container
engine_jar() { ls "$1"/arcadedb-engine-*.jar | grep -v -E 'sources|tests|javadoc' | head -1; }
deps_sha() { ( cd "$1" && ls | grep -v '^arcadedb-engine-' | sort | xargs sha256sum | sha256sum | cut -c1-64 ); }   # every non-engine jar of a library dir
