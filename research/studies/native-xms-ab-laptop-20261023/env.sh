# sourced by run_one.sh / run_ab.sh / stage_a.sh. REMOVE WHEN: the native-xms-ab-laptop study (README in this folder) is finished and its figures are in the report / DECISIONS.
# One wheel, several isolate heap settings. The native library takes run-time options only from ARCADEDB_NATIVE_ISOLATE_ARGS (bindings/python/src/arcadedb_embedded/_native/lib.py forwards it, nothing else); the wheel sets no -Xmx
# and no -Xms, so GraalVM's defaults apply (max heap 80% of RAM, initial heap 128 MB, eden 48 MB). Stage B arms: A = the default (no isolate args at all); B and C = the two candidates stage A picked (stage-a/candidates.txt).
WHEEL=$HOME/build-scratch/native-inline-ab/wheels/dev1/arcadedb_embedded_native-26.10.2.dev1-py3-none-manylinux_2_34_x86_64.whl
WANT_SHA=b9a486957bb578f1fcaf84671eb764048829f7d588d9b5d0271652029b7c2da6
WORK0=${XMS_WORK0:-$HOME/build-scratch/native-xms-ab-laptop-work}
NAT=$WORK0/nat                         # the wheel unzipped (run_ab.sh / stage_a.sh do it once, after the hash check)
PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python   # Python 3.12.13, numpy 2.5.0 (recorded in arms.txt)
ALIAS=$H/alias                         # sitecustomize.py: `import arcadedb_embedded` returns the installed arcadedb_native (probe.py is the one of native-ab-laptop-20261022)
export BENCH_WORK=$WORK0/db            # database directories, wiped by every workload
CAND=${CAND:-$H/stage-a/candidates.txt}   # stage B arms: lines `B<TAB>isolate args<TAB>label` and `C<TAB>...` (written by select.py); arm A is always the default
JVM_PKG=${JVM_PKG:-arcadedb-embedded==26.10.2.post1}   # stage A only: the JVM wheel (uv installs it; stage_a.sh falls back to the local 26.10.2 wheel and says so)
LARGE_ND=${LARGE_ND:-6000000}; LARGE_NV=${LARGE_NV:-2000000}; LARGE_NE=${LARGE_NE:-6000000}   # twice the gc-split scale (3M/1M/3M): a few minutes per run on cores 6,7 (the dry run measures it)
WORKLOADS="cold oltp sql graph large"
isolate_args() { # isolate_args ARM [extra flags] -> the value of ARCADEDB_NATIVE_ISOLATE_ARGS (A: empty = GraalVM defaults)
  local arm=$1; shift
  case $arm in A) echo "$*";; *) echo "$(awk -F'\t' -v a="$arm" '$1==a{print $2}' "$CAND" 2> /dev/null) $*";; esac
}
