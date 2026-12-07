# sourced by run_ab.sh / run_one.sh / prep.sh. REMOVE WHEN: the native-commitsize-ab-laptop study (README in this folder) is finished and its verdict is folded into DECISIONS (bulk-insert commit-size defaults).
# ONE wheel per run of the study, all arms on it; the arms differ only in the commit size the workload passes (commit_ab.py). WHEEL=colstr (default): the columnar prototype 26.10.2.dev1+colstr (the wheel that will ship
# if the columnar A/B passes); WHEEL=dev1: the published 26.10.2.dev1 (the fallback if it fails). Each OUT directory remembers its wheel (run_ab.sh refuses to mix).
BASE=$HOME/build-scratch/native-commitsize-ab
WHEEL=${WHEEL:-colstr}
WHEEL_COLSTR_SRC=$HOME/build-scratch/native-wheel-colstr/dist/arcadedb_embedded_native-26.10.2.dev1+colstr-py3-none-manylinux_2_34_x86_64.whl   # built by bindings/python/native-wheel/build_wheel.py; prep.sh copies it to WHEEL_COLSTR
WHEEL_COLSTR=$BASE/wheels/colstr/arcadedb_embedded_native-26.10.2.dev1+colstr-py3-none-manylinux_2_34_x86_64.whl
SHA_COLSTR=2543aa9243f49c555e10d6c40fe0b2d044bfda8c04d9be2798673f913b36d4b4                  # the same file as native-columnar-ab-laptop-20261025's arm B
TREE_SHA_COLSTR=369c111669fe366570e7af0b46306f7d7ad13811be4be2e0dfc89dcf1fdfcdd7               # find . -type f (no .pyc) | sort | sha256sum | sha256sum
WHEEL_DEV1=$HOME/build-scratch/native-inline-ab/wheels/dev1/arcadedb_embedded_native-26.10.2.dev1-py3-none-manylinux_2_34_x86_64.whl
SHA_DEV1=b9a486957bb578f1fcaf84671eb764048829f7d588d9b5d0271652029b7c2da6
TREE_SHA_DEV1=d30480214e486880b7cfdffab8d26e31dafce4262dcde2dc67e6d61531303b84
case $WHEEL in
  colstr) WHEEL_FILE=$WHEEL_COLSTR; WANT_SHA=$SHA_COLSTR; WANT_TREE=$TREE_SHA_COLSTR;;
  dev1)   WHEEL_FILE=$WHEEL_DEV1;   WANT_SHA=$SHA_DEV1;   WANT_TREE=$TREE_SHA_DEV1;;
  *) echo "env.sh: WHEEL must be colstr or dev1 (got '$WHEEL')" >&2; return 2 2> /dev/null || exit 2;;
esac
TREE=$BASE/x/$WHEEL                                       # the unzipped wheel; PYTHONPATH of every run (commit_ab.py imports arcadedb_native directly: no alias needed)
PYV=3.12
NP=2.5.4                                                  # in the uv cache (the columnar study runs it offline)
# Heap = the laptop's real defaults written as explicit flags, so that a run under quiet_build's systemd scope (MemoryMax read as the machine's RAM) and a run from the night queue are the same:
# native -Xmx = 80% of RAM (GraalVM's default), NO -Xms (initial heap 128 MB, eden 48 MB): the settings of ../native-chunk-gc-20261025 (that study found the GC volume this one tests).
ISOLATE_ARGS="-Xmx$(awk '/MemTotal/{print int($2*0.8/1024)}' /proc/meminfo)m"
SIDE_FLAGS="-XX:+PrintGC -XX:+VerboseGC"                  # sidecar runs only (untimed): GC log, copied bytes
PROG=$H/commit_ab.py
WORK=$BASE/work
