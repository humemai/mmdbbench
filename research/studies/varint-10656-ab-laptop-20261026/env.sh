# sourced by run_ab.sh and run_one.sh (needs $H = this folder). REMOVE WHEN: the upstream PR for ArcadeData/arcadedb#10656 is merged or withdrawn and the numbers are in it.
STUDY=varint-10656-ab-laptop-20261026
BS=$HOME/build-scratch/$STUDY                       # databases and logs live here, never in the folder
RUN1=$H/launch.sh   # run1.sh of the regression sweep with the dry-run change (header of launch.sh); pinned in SHA256SUMS
LIB_A=$HOME/build-scratch/jars-p10656-base/arcadedb-lib; LIB_B=$HOME/build-scratch/jars-p10656-head/arcadedb-lib   # A and Z = base, B = head; the 34 dependency jars are identical, only arcadedb-engine differs
COMMIT_A=9b7cd9a5ebc52b8f0dfdf11b21cf2c22d7382050; COMMIT_B=49eea554c6bbe504f820e82821f4045ce9497492       # main, and branch perf/10656-varint-no-alloc (one commit on top of it)
ND=${ND:-2000000}; NV=${NV:-200000}; DEG=${DEG:-5}  # shapes: documents, vertices, out-edges per vertex (dry runs override)
TPL=$BS/tpl-$ND-$NV-$DEG                           # template database (built once from LIB_A, pinned by tpl.sha); every run copies it inside the container, untimed
REPS=${REPS:-"iter=15 sqlf=15 idx=30 walk=10 hop=15 warm=2 nl=200000 hopn=20000"}   # measured repetitions per phase (see README: sized from the dry run)
XMX=3g; MEM=4g                                      # equal heap and container cap in every arm and family
FAMS="g1 ser"
fam_jdk() { case $1 in g1) echo 25;; ser) echo 21;; esac; }
JOPTS="--add-opens java.base/java.util.concurrent.atomic=ALL-UNNAMED --add-opens java.base/java.nio.channels.spi=ALL-UNNAMED --add-opens java.base/java.lang=ALL-UNNAMED --add-opens java.base/java.nio=ALL-UNNAMED --add-opens java.base/sun.nio.ch=ALL-UNNAMED -Dpolyglot.engine.WarnInterpreterOnly=false"
fam_flags() { case $1 in g1) echo "$JOPTS";; ser) echo "$JOPTS -XX:+UseSerialGC -Xmn48m";; esac; }   # g1: the JVM's default collector (run1.sh adds -XX:+UseCompactObjectHeaders on 25); ser: Serial, young generation 48 MiB (models the native library)
arm_lib() { case $1 in A|Z) echo "$LIB_A";; B) echo "$LIB_B";; esac; }
