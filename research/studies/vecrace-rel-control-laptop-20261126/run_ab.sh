#!/usr/bin/env bash
# Control of vecrace-pr12087-laptop-20261126, added after its main run: the same programs and sizes on the released engine 26.11.1 (the jars of
# the published wheels, the libraries of the 2026-11-17 repro), on the same host and lane class. Not a timed study. OUT=control.
# Exit: 0 done, 2 usage or a changed file, 4 identity or compile failed, 5 not on a lane, 6 a run failed.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
export PATH="$HOME/.local/bin:$PATH"
REL_SHA=a3a5d124572608412aa187f9c4b290e071699473
LIB=$BUILD_SCRATCH/repro409/lib-rel
WORK=$BUILD_SCRATCH/pr12087-rerun-20261126/control
JDK21=$BUILD_SCRATCH/exact-scan-micro-20261106/jdk21
JDK25=$BUILD_SCRATCH/exact-scan-micro-20261106/jdk25
HEAP=3g
BLOCKS=10 SCEN=50
OUT="${OUT:-}"
[ "$OUT" = control ] || {
    echo "OUT must be control (got '$OUT')" >&2
    exit 2
}
O="$HERE/$OUT"
mkdir -p "$O" "$WORK/dbwork" "$WORK/classes"
sha256sum --quiet -c SHA256SUMS || {
    echo "the files differ from SHA256SUMS" >&2
    exit 2
}
(cd "$LIB" && sha256sum --quiet -c "$HERE/lib-rel.sha256" && [ "$(ls | wc -l)" = "$(wc -l <"$HERE/lib-rel.sha256")" ]) || {
    echo "the released libraries are not the pinned ones" >&2
    exit 4
}
allowed="$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
lane="${HUMEM_HOST_LANE:-}"
if [ "$(nproc)" != 2 ] || [[ "$lane" != compare[12] && "$lane" != timed ]]; then
    printf 'refused: Cpus_allowed_list=%s HUMEM_HOST_LANE=%s nproc=%s; this study needs the two cores of one compare lane\n' "$allowed" "$lane" "$(nproc)" | tee "$O/REFUSED.txt" >&2
    exit 5
fi
{
    printf 'started %s\nhost %s\nkernel %s\nlabel %s\nkit %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "$(sha256sum SHA256SUMS | cut -d' ' -f1)"
    printf 'nproc %s Cpus_allowed_list %s lane %s nice %s\n' "$(nproc)" "$allowed" "$lane" "$(nice)"
    grep -E 'MemTotal|MemAvailable' /proc/meminfo
    printf 'rel %s\n' "$REL_SHA"
    "$JDK21/bin/java" -version 2>&1 | head -n 3
    "$JDK25/bin/java" -version 2>&1 | head -n 3
} >>"$O/env.txt"
CP="$LIB/*"
"$JDK21/bin/javac" -nowarn -d "$WORK/classes" -cp "$CP" "$HERE/Repro.java" "$HERE/PhaseSplitRepro.java" "$HERE/PhaseWindowSearchRepro.java" || exit 4

run_jvm() { # jdk class args...
    local jdk=$1 cls=$2
    shift 2
    local home flags=()
    if [ "$jdk" = 21 ]; then
        home=$JDK21
    else
        home=$JDK25
        flags+=(--sun-misc-unsafe-memory-access=allow)
    fi
    timeout 3600 "$home/bin/java" -Xmx"$HEAP" --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED "${flags[@]}" \
        -Djava.awt.headless=true -Dfile.encoding=UTF8 --add-opens=java.base/java.util.concurrent.atomic=ALL-UNNAMED \
        -Djava.util.logging.config.file="$HERE/log.properties" -cp "$CP:$WORK/classes" "$cls" "$@" </dev/null
}

fail=0
for jdk in 21 25; do
    for cls in PhaseSplitRepro PhaseWindowSearchRepro; do
        f="$O/det-$cls-rel-$jdk.out"
        [ -f "$f.ok" ] && continue
        rc=0
        run_jvm "$jdk" "$cls" "$WORK/dbwork" >"$f" 2>&1 || rc=$?
        echo "exit $rc" >>"$f"
        if grep -q '^TOTALS ' "$f"; then
            touch "$f.ok"
        else
            echo "no TOTALS in $f (exit $rc)" >&2
            fail=1
        fi
    done
done
for ((k = 1; k <= BLOCKS; k++)); do
    jdks=(21 25)
    if ((k % 2 == 0)); then jdks=(25 21); fi
    for jdk in "${jdks[@]}"; do
        f="$O/race-rel-$jdk-b$k"
        [ -f "$f.totals" ] && continue
        echo "block $k rel JDK $jdk start $(date -Is) load $(cut -d' ' -f1-3 /proc/loadavg)" | tee -a "$O/blocks.log"
        rc=0
        run_jvm "$jdk" Repro "$SCEN" --dir "$WORK/dbwork" --totals "$f.totals" >"$f.out" 2>&1 || rc=$?
        echo "block $k rel JDK $jdk end rc=$rc $(date -Is)" | tee -a "$O/blocks.log"
        if [ "$rc" != 0 ] || [ ! -f "$f.totals" ] || grep -q 'HARNESS ERROR' "$f.out"; then
            fail=1
            rm -f "$f.totals"
        fi
    done
done
rm -rf -- "$WORK/dbwork"
uv run --no-project --python 3.12 python -I "$HERE/summarize.py" "$O" "$REL_SHA" "$BLOCKS" "$SCEN" >"$O/analysis.txt" || fail=1
cat "$O/analysis.txt"
printf 'finished %s fail %s\n' "$(date -Is)" "$fail" >>"$O/env.txt"
[ "$fail" = 0 ] || exit 6
exit 0
