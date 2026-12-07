# sourced by run_one.sh / run_ab.sh / flagcheck.sh. REMOVE WHEN: the native-maxheap50-ab-laptop study (README in this folder) is finished and its figures are in the report / DECISIONS.
# One wheel, two max-heap settings. The native library takes run-time options only from ARCADEDB_NATIVE_ISOLATE_ARGS (bindings/python/src/arcadedb_embedded/_native/lib.py forwards it, nothing else); the wheel sets no -Xmx
# and no -Xms, so GraalVM's defaults apply (max heap 80% of RAM, initial heap 128 MB). Arm A = the default (no isolate args at all); arm B = $B_ARGS (max heap 50% of RAM, nothing else).
WHEEL=$HOME/build-scratch/native-inline-ab/wheels/dev1/arcadedb_embedded_native-26.10.2.dev1-py3-none-manylinux_2_34_x86_64.whl
WANT_SHA=b9a486957bb578f1fcaf84671eb764048829f7d588d9b5d0271652029b7c2da6
WORK0=${MH_WORK0:-$HOME/build-scratch/native-maxheap50-ab-laptop-work}
NAT=$WORK0/nat                         # the wheel unzipped (run_ab.sh / flagcheck.sh do it once, after the hash check)
PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python   # Python 3.12.13, numpy 2.5.0 (recorded in arms.txt)
ALIAS=$H/alias                         # sitecustomize.py: `import arcadedb_embedded` returns the installed arcadedb_native (probe.py is the one of native-ab-laptop-20261022)
export BENCH_WORK=$WORK0/db            # database directories, wiped by every workload
B_ARGS=${B_ARGS:--XX:MaximumHeapSizePercent=50}             # arm B: the flag found by flagcheck.sh (README step 1)
LARGE_ND=${LARGE_ND:-6000000}; LARGE_NV=${LARGE_NV:-2000000}; LARGE_NE=${LARGE_NE:-6000000}   # the scale of native-xms-ab-laptop-20261023 (3.6-5.5 min per run on cores 6,7)
WORKLOADS="cold oltp sql graph large"
isolate_args() { # isolate_args ARM [extra flags] -> the value of ARCADEDB_NATIVE_ISOLATE_ARGS (A: empty = GraalVM defaults)
  local arm=$1; shift
  case $arm in A) echo "$*";; B) echo "$B_ARGS $*";; esac
}
