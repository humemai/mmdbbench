#!/usr/bin/env bash
# test_candidate.sh   (2026-11-14; PRIVATE .notes tooling, written by a session that ran nothing)
#
# Runs the bindings test suites of the integration commit against the two BUILT candidate wheels (build_candidate.sh must have written build.done):
#   1 jvm-changed     the test files the five draft PRs add or change (git diff 26.11.1.post2..commit -- tests), the ones the JVM wheel collects
#   2 jvm-full        the whole suite against the JVM wheel, as test-jvm.yml: uv run --no-project --with "<wheel>[test]" python -m pytest tests/ (no -m filter: the
#                     server, server_wire and integration markers all run, as in the workflow; no -x, no -n), then its two skip guards
#   3 native-changed  the changed files the native wheel collects, through native/wheel/parity_wheel.py (the way test-native.yml tests the native wheel: the native
#                     wheel has no `test` extra, so CLAUDE.md's "<wheel>[test]" line does not apply to it; parity_wheel runs one pytest process per file)
#   4 native-full     the whole parity suite, with the workflow's dependency list and its gate (no failure, error, crash, timeout, or uncounted skip; NOTYET and NA-JVM are counted)
# A red stage does not stop the next one (every stage runs; the exit code is 1 when any is red). Per-test time limit: the repo has none beyond
# faulthandler_timeout = 600 (a stack dump, not a kill); parity_wheel kills a file after 900 s; every stage also sits under an outer `timeout`.
# Ports: the tests take free ports themselves (server.get_http_port(), _free_ports()); nothing here binds one. Network: uv resolves the test extras from PyPI
# (cached after the first run); the tests themselves reach the network only where they say so.
# Tests run from a git archive of the same commit (never from the worktree), with the wheel, not the source tree, on the path.
# zsh trap (found 2026-11-14 on this laptop, uv 0.13.4): in the zsh of the Bash tool, "$W[test]" is a parameter SUBSCRIPT, expands to an empty string and
# uv then runs python with NOTHING installed (no wheel, no extras, no error). This file is bash and writes "${JW}[test]"; type that form in any interactive try.
# The uv cache already holds every package of both environments (checked with UV_OFFLINE=1): the stages download nothing.
# CPUs: cores come from HEAVY_CPUS (quiet_build sets it; default 0-3,8-13). parity_wheel's own default --cores (0-5,8-11) would take cores 4,5: it is always passed.
# Logs and verdicts: $ROOT/test-logs/<stage>.log, .xml/.tsv, SUMMARY.txt; markers tests.ran (all four stages ran) and tests.pass (and all green).
set -uo pipefail

D=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/post3-candidate-local-20261114
ROOT=$BUILD_SCRATCH/post3-candidate-local
WT=$BUILD_SCRATCH/post3-integration
BASE_SHA=14548090045494d8ce1d1595aea813e84ee7fa67
VERSION=${CAND_VERSION:-26.11.1.post3.dev0}
PLAT_RE=manylinux_2_28_x86_64
JW=$ROOT/jvm/arcadedb_jvm-$VERSION-py3-none-$PLAT_RE.whl
NW=$ROOT/native/arcadedb-$VERSION-py3-none-$PLAT_RE.whl
CPUS=${HEAVY_CPUS:-0-3,8-13}
SRC=$ROOT/work/test-src
LOGS=$ROOT/test-logs
export UV_PYTHON_DOWNLOADS=never

fail() {
    echo "test_candidate: $*" >&2
    exit 2
}
stamp() { date -Is; }

for t in git uv timeout tar sha256sum; do command -v "$t" > /dev/null || fail "$t not found"; done
[ -e "$ROOT/build.done" ] || fail "no build.done in $ROOT: build_candidate.sh did not finish both wheels"
[ ! -e "$ROOT/tests.ran" ] || fail "$ROOT/tests.ran exists: the tests already ran (move test-logs and tests.ran away on purpose to redo it)"
(cd "$ROOT" && sha256sum -c SHA256SUMS > /dev/null) || fail "the wheels differ from SHA256SUMS"
COMMIT=$(cat "$ROOT/COMMIT.txt")
[ "${#COMMIT}" = 40 ] || fail "no pinned commit in $ROOT/COMMIT.txt"
mkdir -p "$ROOT/work" "$LOGS"
case "$SRC" in "$ROOT"/work/?*) rm -rf "$SRC" ;; *) fail "refusing to remove $SRC" ;; esac
mkdir -p "$SRC"
git -C "$WT" archive "$COMMIT" | tar -x -C "$SRC" || fail "git archive of $COMMIT failed"
[ -f "$SRC/tests/conftest.py" ] && [ -f "$SRC/native/wheel/parity_wheel.py" ] || fail "the archive in $SRC is not the repository"

# the changed test files: tests/test_*.py of 26.11.1.post2..commit (conftest.py is not a test file)
mapfile -t CHANGED < <(git -C "$WT" diff --name-only "$BASE_SHA..$COMMIT" -- tests | sed -n 's#^tests/\(test_[^/]*\.py\)$#\1#p')
[ "${#CHANGED[@]}" -ge 1 ] || fail "no changed test file between $BASE_SHA and $COMMIT (an empty list would pass for nothing)"
mapfile -t JVM_FILES < <(uv run --no-project --python 3.12 python -I "$D/select_tests.py" "$SRC" jvm "${CHANGED[@]}" 2> "$LOGS/select-jvm.txt")
mapfile -t NATIVE_FILES < <(uv run --no-project --python 3.12 python -I "$D/select_tests.py" "$SRC" native "${CHANGED[@]}" 2> "$LOGS/select-native.txt")
[ "${#JVM_FILES[@]}" -ge 1 ] && [ -n "${JVM_FILES[0]}" ] || fail "no changed test file is collected by the JVM wheel (see $LOGS/select-jvm.txt)"
[ "${#NATIVE_FILES[@]}" -ge 1 ] && [ -n "${NATIVE_FILES[0]}" ] || fail "no changed test file is collected by the native wheel (see $LOGS/select-native.txt)"
NATIVE_CSV=$(IFS=,; echo "${NATIVE_FILES[*]}")
{
    echo "commit $COMMIT, version $VERSION, cpus $CPUS, started $(stamp)"
    echo "changed test files (${#CHANGED[@]}): ${CHANGED[*]}"
    echo "JVM stage 1 (${#JVM_FILES[@]}): ${JVM_FILES[*]}"
    echo "native stage 3 (${#NATIVE_FILES[@]}): ${NATIVE_FILES[*]}"
    cat "$LOGS/select-jvm.txt" "$LOGS/select-native.txt"
} | tee "$LOGS/SUMMARY.txt"

RED=0
note() { echo "$*" | tee -a "$LOGS/SUMMARY.txt"; }

# ---- JVM: the test-jvm.yml command, one stage per argument list
jvm_pytest() { # NAME TIMEOUT_S ARGS... ; runs from the archive, wheel + test extra in a throwaway environment, no cache provider, no -x, no -n
    local name=$1 limit=$2
    shift 2
    cd "$SRC" || return 99
    timeout --kill-after=60 "$limit" uv run --no-project --python 3.12 --reinstall-package arcadedb-jvm --with "${JW}[test]" \
        python -m pytest "$@" -p no:cacheprovider --tb=short --junitxml="$LOGS/$name.xml"
}

jvm_guards() { # NAME : the two skip guards of test-jvm.yml on the junit XML, and the counts
    local name=$1 xml=$LOGS/$1.xml total failed skipped errors xf imp
    [ -s "$xml" ] || {
        echo "no junit XML for $name"
        return 1
    }
    total=$(grep -oE 'tests="[0-9]+"' "$xml" | grep -oE '[0-9]+' | head -1)
    failed=$(grep -oE 'failures="[0-9]+"' "$xml" | grep -oE '[0-9]+' | head -1)
    skipped=$(grep -oE 'skipped="[0-9]+"' "$xml" | grep -oE '[0-9]+' | head -1)
    errors=$(grep -oE 'errors="[0-9]+"' "$xml" | grep -oE '[0-9]+' | head -1)
    xf=$({ grep -oE '<skipped[^>]*type="pytest.xfail"' "$xml" || true; } | wc -l | tr -d ' ')
    echo "$name: tests=${total:-0} failures=${failed:-0} errors=${errors:-0} skipped=${skipped:-0} of which expected failures (strict xfail)=$xf"
    [ "${total:-0}" -gt 0 ] || {
        echo "$name: no test ran (an empty run passes for nothing)"
        return 1
    }
    imp=$(grep -oE 'could not import .[a-zA-Z0-9_.]+.' "$xml" | sort -u || true)
    if [ -n "$imp" ]; then
        echo "$name: tests skipped because dependencies are missing: $imp"
        return 1
    fi
    uv run --no-project --python 3.12 python -I "$SRC/scripts/check_test_skips.py" "$xml" --platform linux/amd64 || return 1
    [ "${failed:-0}" = 0 ] && [ "${errors:-0}" = 0 ] || return 1
}

stage_jvm() { # NAME TIMEOUT_S ARGS...
    local name=$1 rc
    note "$(stamp) stage $name start"
    jvm_pytest "$@" > "$LOGS/$name.log" 2>&1
    rc=$?
    jvm_guards "$name" >> "$LOGS/$name.guards.txt" 2>&1
    local grc=$?
    cat "$LOGS/$name.guards.txt" | tee -a "$LOGS/SUMMARY.txt"
    note "$(stamp) stage $name end: pytest rc=$rc guards rc=$grc"
    if [ "$rc" != 0 ] || [ "$grc" != 0 ]; then RED=1; fi
}

# ---- native: native/wheel/parity_wheel.py with the dependency list of test-native.yml
parity_gate() { # TSV KEY PY : the awk gate of test-native.yml (no failure, error, crash, timeout or uncounted skip; NOTYET and NA-JVM are counted)
    [ -s "$1" ] || {
        echo "no parity table $1"
        return 1
    }
    KEY=$2 PY=$3 awk -F'\t' '
    NR == 1 { next }
    $1 == "TOTAL" { passed = $2; failed = $3; err = $4; notyet = $5; na = $6; skipped = $7; tot = 1; next }
    $8 ~ /^FLAKY-CRASH/ { flaky = flaky " " $1 "(" $8 ")"; next }
    $8 != "" { bad = bad " " $1 "(" $8 ")" }
    END {
      if (!tot) { print "no TOTAL row" > "/dev/stderr"; exit 1 }
      printf "parity %s py%s: passed=%s failed=%s error=%s notyet=%s na_jvm=%s skipped=%s\n", ENVIRON["KEY"], ENVIRON["PY"], passed, failed, err, notyet, na, skipped
      if (flaky != "") printf "FLAKY-CRASH (died without a result, passed on the one retry; first exit code in brackets):%s\n", flaky
      if (bad != "") { print "files with a status:" bad > "/dev/stderr"; exit 1 }
      if (passed + 0 == 0 || failed + 0 != 0 || err + 0 != 0) exit 1
      if (skipped + 0 != 0) { print "skipped tests that are neither NOTYET nor NA-JVM: " skipped > "/dev/stderr"; exit 1 }
    }' "$1"
}

stage_native() { # NAME TIMEOUT_S FILES_CSV_OR_EMPTY
    local name=$1 limit=$2 files=$3 rc grc tsv=$LOGS/$1.tsv
    note "$(stamp) stage $name start"
    (
        cd "$SRC" || exit 99
        files_arg=()
        [ -z "$files" ] || files_arg=(--files "$files")
        timeout --kill-after=60 "$limit" uv run --no-project --python 3.12 --reinstall-package arcadedb --with "$NW" --with pytest --with setuptools --with numpy --with requests \
            --with jpype1 --with pyarrow --with polars --with pandas --with duckdb --with networkx --with "psycopg[binary]" --with adbc-driver-postgresql \
            --with redis --with neo4j --with ladybug \
            python native/wheel/parity_wheel.py --repo "$SRC" --out "$tsv" --cores "$CPUS" ${files_arg[@]+"${files_arg[@]}"}
    ) > "$LOGS/$name.log" 2>&1
    rc=$?
    parity_gate "$tsv" linux-x86_64 3.12 > "$LOGS/$name.guards.txt" 2>&1
    grc=$?
    cat "$LOGS/$name.guards.txt" | tee -a "$LOGS/SUMMARY.txt"
    note "$(stamp) stage $name end: parity rc=$rc gate rc=$grc"
    if [ "$rc" != 0 ] || [ "$grc" != 0 ]; then RED=1; fi
}

stage_jvm jvm-changed 1800 "${JVM_FILES[@]/#/tests/}"
stage_jvm jvm-full 3600 tests/
stage_native native-changed 1800 "$NATIVE_CSV"
stage_native native-full 5400 ""

note "$(stamp) all four stages ran; red=$RED"
echo "all four stages ran $(stamp) red=$RED" > "$ROOT/tests.ran"
if [ "$RED" = 0 ]; then
    echo "all green $(stamp)" > "$ROOT/tests.pass"
fi
exit "$RED"
