# shellcheck shell=bash
# env.sh: sourced by every script of pr11319-binary-rerank-ab-laptop-20261105 (bash; laptop only; nothing here touches mini).
# It sources the jvgap java-layer env.sh READ ONLY (the originals are never edited) with L1MAIN=<base sha10>, L1BINRR=1, and then redefines the three things this study needs:
#   CLS     the study's OWN classes dir (build.sh compiles the unchanged jvgap harness sources + AnswerCheck into it)
#   OUT/WORK under ~/build-scratch/pr11319-binary-rerank-ab (PR11319_SCR overrides: dry.sh uses a private tree), never the layer1-out-* trees of finished studies
#   cp_for ENGINE_JAR: the classpath of one arm = our classes + JMH libs + EVERY jar of the BASE jars dir except the engine jar, which is the one given (so arm B = arm A with exactly ONE jar swapped;
#   the network jar and all third-party jars are the base's for every arm; the shaded ha-raft jar, which bundles engine classes, is not in either dir (build-engine-jars.yml exclude-ha-raft-shaded=true) and
#   arcadedb-*-shaded jars are skipped by the case below anyway).
STUDY=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd); REPROS=$(dirname "$STUDY"); JL=$REPROS/vector-quant-screen-20261025/java-layer
SHA_A=992333cb60; SHA_B=efe93a598d   # verify on merge: A = first parent of PR 11319's merge commit, B = the merge commit
FULL_A=992333cb6072b1531d41ddbd55c0aa303ba744b6; FULL_B=efe93a598d007d9bb23225ba1dcd4998b088a2ea
JARS_A=${JARS_A:-$HOME/build-scratch/jars-$SHA_A/arcadedb-lib}; JARS_B=${JARS_B:-$HOME/build-scratch/jars-$SHA_B/arcadedb-lib}
PRS=${PR11319_SCR:-$HOME/build-scratch/pr11319-binary-rerank-ab}
export L1MAIN=$SHA_A L1BINRR=1 L1OUT=$PRS/out L1WORK=$PRS/work MJARS=$JARS_A
. "$JL/env.sh" || return 1
CLS=$STUDY/classes
ENGINE_A=$(ls "$JARS_A"/arcadedb-engine-*.jar 2> /dev/null | head -1); ENGINE_B=$(ls "$JARS_B"/arcadedb-engine-*.jar 2> /dev/null | head -1)
cp_for() { local eng=$1 c="$CLS" j b; for j in "$JL"/target/lib/*.jar; do c="$c:$j"; done
  for j in "$JARS_A"/*.jar; do b=${j##*/}; case $b in arcadedb-engine-*) c="$c:$eng";; arcadedb-network-*) c="$c:$j";; arcadedb-*) ;; *) c="$c:$j";; esac; done; echo "$c"; }
# arm names: <base arm> (A: base engine), <base arm>-head (B: PR head engine), <base arm>-aa (Z: base engine again, the A/A arm). Files, calibration and -p arm= use the base arm name.
base_arm() { local a=${1%-head}; echo "${a%-aa}"; }
arm_engine() { case $1 in *-head) echo "$ENGINE_B";; *) echo "$ENGINE_A";; esac; }
# PRE-REGISTERED settings (the jvgap calibrations on dbpedia-openai3-1536-100000, recall@10 >= 0.95; NOT recalibrated, prep only checks the recall at them): "efSearch rerank"
arm_set() { case $(base_arm "$1") in ad-BINARY) echo "20 10";; ad-NONE) echo "50 0";; jv-BQ) echo "50 10";; *) return 1;; esac; }
# metrics per arm: only the ad-BINARY trio runs qps1 and qpsN (info); every other arm is timed for lat only
arm_metrics() { case $(base_arm "$1") in ad-BINARY) echo "lat qps1 qpsN";; *) echo "lat";; esac; }
