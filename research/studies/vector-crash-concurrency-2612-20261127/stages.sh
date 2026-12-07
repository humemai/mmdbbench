# shellcheck shell=bash
# Stages of the study, sourced by run_ab.sh (which sets HERE, O, WORK, PHASE, DRY and the config.env pins). run_phase is the entry.
# stdout and stderr of every process go to separate files: the engine's log lines are not newline-terminated when the main thread prints, so one
# shared file can glue a result line to the end of a log line (the seed bug of 2026-11-09).

py() { uv run --no-project --python 3.12 python -I -B "$@"; }
jdkdir() { local v="VC_JDK$1"; echo "${!v}"; }
failures=0
note_failure() { echo "FAILED: $*" | tee -a "$O/failures.txt" >&2; failures=$((failures + 1)); }
stop_stage() { note_failure "$*"; return 4; }

# vm JDK ARGS...: the one place a runtime is started (in a dry run: the stand-in, which loads no engine)
vm() {
    local v=$1
    shift
    if [ "$DRY" = 1 ]; then py "$HERE/standin/fake_vm.py" "$v" "$@"; else timeout 7200 "$(jdkdir "$v")/bin/java" "$@"; fi
}

jflags_of() { # jflags_of JDK HEAP
    local f="--add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Djava.awt.headless=true --add-opens=java.base/java.util.concurrent.atomic=ALL-UNNAMED --add-opens=java.base/java.nio.channels.spi=ALL-UNNAMED --add-opens=java.base/java.lang=ALL-UNNAMED -Darcadedb.polyglotEngineEnabled=false -XX:+UseG1GC -Xmx$2"
    [ "$1" = 25 ] && f="$f --sun-misc-unsafe-memory-access=allow -XX:+UseCompactObjectHeaders"
    echo "$f"
}

fetch_engine() {
    local wheel
    wheel="$VC_BASE/wheel/$(basename "$VC_WHEEL_URL")"
    mkdir -p "$VC_BASE/wheel"
    [ -f "$wheel" ] || { curl -fsSL --retry 3 -o "$wheel.part" "$VC_WHEEL_URL" && mv "$wheel.part" "$wheel"; } || return 1
    echo "$VC_WHEEL_SHA256  $wheel" | sha256sum --quiet -c - || return 1
    JARS="$WORK/jars"
    py "$HERE/fill.py" extract "$wheel" "$JARS" "$VC_ENGINE_VERSION" || return 1
    ENGINE_JAR="$JARS/arcadedb-engine-$VC_ENGINE_VERSION.jar"
    echo "$VC_ENGINE_JAR_SHA256  $ENGINE_JAR" | sha256sum --quiet -c - || return 1
    # the engine jar first, then every other jar of the release directory except the shaded ones and other engine jars
    CP="$({ echo "$ENGINE_JAR"; find "$JARS" -name '*.jar' ! -name '*shaded*' ! -name 'arcadedb-engine-*' | LC_ALL=C sort; } | paste -sd: -)"
}

compile_all() {
    local v d want
    for v in 25 21; do
        d="$O/classes$v"
        mkdir -p "$d"
        if [ "$DRY" = 1 ]; then
            touch "$d/CrashStudy.class" "$d/ConcStudy.class"
        else
            want="VC_JDK${v}_RUNTIME"
            grep -qF "\"${!want}\"" "$(jdkdir "$v")/release" || { echo "JDK $v is not ${!want}" >&2; return 1; }
            "$(jdkdir "$v")/bin/javac" --add-modules jdk.incubator.vector -cp "$CP" -d "$d" "$HERE"/src/*.java >"$O/compile$v.log" 2>&1 || { cat "$O/compile$v.log" >&2; return 1; }
        fi
        [ -e "$d/CrashStudy.class" ] && [ -e "$d/ConcStudy.class" ] || return 1
    done
}

seed() { # seed CLASS DB N0 (with JDK 25)
    local o
    o="$O/seed-$(basename "$2")"
    # shellcheck disable=SC2046
    vm 25 $(jflags_of 25 "$VC_HEAP_B") "-Dvcc.engine.build=$VC_ENGINE_BUILD" -cp "$CP:$O/classes25" "$1" seed "$2" "$3" >"$o.out" 2>"$o.err" && grep -q '^SEEDED ' "$o.out" && return 0
    echo "seed $1 $2 failed; stdout and the end of stderr follow" >&2
    cat "$o.out" >&2
    tail -n 15 "$o.err" >&2
    return 1
}

seed_templates() { # seed_templates a|b|smoke
    local n
    mkdir -p "$WORK/tmpl"
    if [ "$1" != b ]; then seed CrashStudy "$WORK/tmpl/a-n$A_N0" "$A_N0" || return 1; fi
    if [ "$1" != a ]; then
        for n in $(printf '%s\n' $B_SIZES $LIGHT_SIZES | sort -nu); do seed ConcStudy "$WORK/tmpl/b-n$n" "$n" || return 1; done
    fi
}

drive() { # drive JDK KP ITERS [extra -D...]: rc 0 enough valid kills, 1 too few (the judge says INCOMPLETE), other: the driver broke
    local v=$1 kp=$2 it=$3 rc=0
    shift 3
    vm "$v" -Xmx128m -cp "$CP:$O/classes$v" "-Dvcc.java=$(jdkdir "$v")/bin/java" "-Dvcc.jflags=$(jflags_of "$v" "$VC_HEAP_A")" "-Dvcc.cp=$CP:$O/classes$v" \
        "-Dvcc.engine.build=$VC_ENGINE_BUILD" "$@" CrashStudy drive "$v" "$kp" "$it" "$WORK/tmpl/a-n$A_N0" "$WORK/jdk$v" "$A_N0" "$O/results-jdk$v.txt" \
        >>"$O/drive-jdk$v.out" 2>>"$O/drive-jdk$v.err" || rc=$?
    echo "$(date +%T) jdk $v kp $kp rc $rc"
    return "$rc"
}

study_a() {
    local v kp it rc d
    for v in $JDKS; do
        drive "$v" calib 5 || { note_failure "calibration on jdk $v"; continue; }
        d="$(sed -n 's/^D_MS=\([0-9]*\).*/\1/p' "$O/results-jdk$v.txt" | tail -1)"
        [ -n "$d" ] && [ "$d" -gt 0 ] || { note_failure "no usable calibration D on jdk $v"; continue; }
        for kp in $A_KPS; do
            it=$A_ITERS
            [ "$kp" != control ] || it=$A_CONTROL_ITERS
            rc=0
            drive "$v" "$kp" "$it" "-Dvcc.D=$d" || rc=$?
            [ "$rc" -le 1 ] || note_failure "jdk $v kill point $kp rc $rc"
        done
    done
}

cell() { # cell JDK LABEL EXTRA_FLAG MODE ARGS...: rc 3 is a hang, which the result line reports and the judge fails
    local v=$1 label=$2 extra=$3 rc=0
    shift 3
    # shellcheck disable=SC2046
    vm "$v" $(jflags_of "$v" "$VC_HEAP_B") "$extra" "-Dvcc.engine.build=$VC_ENGINE_BUILD" -cp "$CP:$O/classes$v" ConcStudy "$@" >"$O/jdk$v/$label.txt" 2>"$O/jdk$v/$label.err" || rc=$?
    echo "$(date +%T) jdk $v cell $label rc $rc"
    [ "$rc" = 0 ] || [ "$rc" = 3 ] || note_failure "jdk $v cell $label rc $rc"
}

study_b() {
    local v rep n m p d label
    for v in $JDKS; do
        mkdir -p "$O/jdk$v"
        for rep in $(seq 1 "$B_REPS"); do
            for n in $B_SIZES; do
                label="h-n$n-r$rep" d="$WORK/db-jdk$v"
                rm -rf "${d:?}" && cp -r "$WORK/tmpl/b-n$n" "$d"
                cell "$v" "$label" -Dvcc.cell=1 cell "$d" 4 4 "$B_SECS" "$n" "$label"
            done
            for n in $LIGHT_SIZES; do
                label="l-n$n-r$rep" d="$WORK/db-jdk$v"
                rm -rf "${d:?}" && cp -r "$WORK/tmpl/b-n$n" "$d"
                cell "$v" "$label" -Dvcc.cell=1 cell "$d" 1 1 "$B_SECS" "$n" "$label"
            done
        done
        for rep in $(seq 1 "$B_REPS"); do
            for m in $MANY_M; do
                for p in 1 4; do
                    [ "$m" -gt 1 ] || [ "$p" = 1 ] || continue
                    label="m-M$m-p$p-r$rep" d="$WORK/db-jdk$v"
                    rm -rf "${d:?}"
                    cell "$v" "$label" "-Darcadedb.vectorIndex.maxConcurrentRebuilds=$p" many "$d" "$m" "$MANY_SECS" "$label"
                done
            done
        done
        rm -rf "${WORK:?}/db-jdk$v"
    done
}

judge() { # judge a|b: appends to analysis.txt, returns score.py's status
    local rc=0
    py "$HERE/score.py" "$1" "$O" >>"$O/analysis.txt" 2>&1 || rc=$?
    cat "$O/analysis.txt"
    return "$rc"
}

run_phase() {
    export JDKS="25 21" A_N0=5000 A_KPS="control insert aftercommit rebuild swap graphwrite reopen" A_ITERS=20 A_CONTROL_ITERS=40
    export B_SIZES="500 999 1000 1500 5000 20000 100000" LIGHT_SIZES="500 1000 20000" MANY_M="1 4 16 64" B_REPS=3 B_SECS=90 MANY_SECS=75
    if [ "$PHASE" = smoke ]; then
        A_ITERS=2 A_CONTROL_ITERS=6 B_SIZES=1000 LIGHT_SIZES="" MANY_M=4 B_REPS=1 B_SECS=15 MANY_SECS=15
    fi
    fetch_engine || { stop_stage "engine wheel or jar differs from its pin"; return; }
    compile_all || { stop_stage "compile"; return; }
    seed_templates "$PHASE" || { stop_stage "seed"; return; }
    : >"$O/analysis.txt"
    local jrc=0
    case "$PHASE" in
    a) study_a && { judge a || jrc=$?; } ;;
    b) study_b && { judge b || jrc=$?; } ;;
    smoke)
        study_a
        study_b
        judge a || true
        judge b || true
        echo "smoke: never a result" | tee -a "$O/analysis.txt"
        ;;
    esac
    echo "process failures: $failures" | tee -a "$O/analysis.txt"
    [ "$failures" = 0 ] || return 4
    [ "$jrc" = 0 ] || [ "$jrc" = 3 ] || return 4
    return "$jrc"
}
