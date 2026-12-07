# sourced by pair_ab.sh and py.sh (H = the kit folder). The pins and sizes are config.env; a dry run adds the stand-in env file that fill.py standin wrote.
set -a
. "$H/config.env"
[ -z "${KIT_STANDIN_ENV:-}" ] || . "$KIT_STANDIN_ENV"
set +a
case "$KIT_TREES" in PENDING|"") echo "env.sh: pins are not filled in (fill.py pypi)" >&2; exit 1;; esac
TREE_NATIVE=$KIT_TREES/native; TREE_JVM=$KIT_TREES/jvm
BASE=${KIT_WORK/#\~/$HOME}
PYV=$KIT_PYTHON
dep() { local d; for d in $KIT_DEPS; do case $d in "$1"==*) echo "${d#*==}";; esac; done; }
NP=$(dep numpy); PD=$(dep pandas); PL=$(dep polars); PA=$(dep pyarrow); PS=$(dep psutil); JP=${KIT_DEPS_JVM#*==}
# Heap = KIT_HEAP (config.env), the same explicit -Xmx for both packages in every run (addendum 2026-12-06 of PREREG.md). It replaces the package defaults (JVM: -XX:MaxRAMPercentage=50 from arcadedb/jvm.py; native: 50% of the RAM it sees), so a job peaks at a known size.
JVM_HEAP_ARGS="-Xmx${KIT_HEAP:?env.sh: KIT_HEAP is not set in config.env}"
NATIVE_ISOLATE_ARGS="-Xmx${KIT_HEAP}"
PROG=$H/prog
