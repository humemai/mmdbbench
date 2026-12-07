#!/usr/bin/env bash
# rehearse.sh <built folder of build_and_copy.sh> <store tar of a landing> <work folder that does not exist>
# The stand-in dry run of the two study folders on the laptop. Every claim is started as the Worker starts it (`bash ./run_ab.sh` with OUT and the
# HUMEM_HOST_* variables), through the real cell_driver.py and the real runner.main() of the frozen tree; standin_runner.py replaces the cell itself.
# No container program is started and nothing is measured. Exit 0 when every scenario ends as expected.
set -euo pipefail
BUILT="$(cd "$1" && pwd)"
STORE="$(realpath "$2")"
W="$3"
NOTES="$(cd "$(dirname "$0")/.." && pwd)"
test ! -e "$W"
mkdir -p "$W/bin"
W="$(cd "$W" && pwd)"
study_of() { nice -n 19 uv run --no-project python -I -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$NOTES/studies.json" "$1"; }
S="$(study_of s)"
M="$(study_of m)"
ln -s "$(uv python find 3.14)" "$W/bin/python3"
export PATH="$W/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
tar -xOzf "$STORE" runs.jsonl >"$W/template.jsonl"
fails=0

fresh() { # fresh <name> <study>: a copy of a built folder
    mkdir -p "$W/$1"
    cp -a "$BUILT/$2" "$W/$1/$2"
    (cd "$W/$1/$2" && sha256sum --quiet -c SHA256SUMS)
}

claim() { # claim <expected rc> <study dir> <OUT> [extra VAR=value ...]: one claim in the stand-in
    local want="$1" dir="$2" out="$3" rc=0
    shift 3
    (cd "$dir" && env OUT="$out" HUMEM_HOST_LANE=solo HUMEM_HOST_CPUS=0-11 HUMEM_HOST_MEMORY_GB=16 CMP_LOCAL=1 CMP_LOCAL_CPUS=0-11 \
        CMP_FAKE_ENGINE="python3 $NOTES/standin/standin_runner.py" STANDIN_TEMPLATE="$W/template.jsonl" STANDIN_CALLS="$W/container-calls.log" "$@" \
        bash ./run_ab.sh) >"$W/last.txt" 2>&1 || rc=$?
    grep -E '^(PASS|FAIL|SKIP|TIMEOUT|RESULT|REFUSED)' "$W/last.txt" || tail -n 5 "$W/last.txt"
    if [ "$rc" = "$want" ]; then
        echo "== as expected: $out ended rc $rc"
    else
        echo "== UNEXPECTED: $out ended rc $rc, expected $want"
        fails=$((fails + 1))
    fi
}

echo "### 1. the queue in order: smoke, then rounds 1 to 3"
fresh run "$M"
fresh run "$S"
claim 0 "$W/run/$M" m1-crsmoke
for r in 1 2 3; do claim 0 "$W/run/$S" "s$r-crateoltp"; done

echo "### 2. a label that is not this study's"
claim 2 "$W/run/$S" m1-crsmoke
claim 2 "$W/run/$S" s1-nothing

echo "### 3. round 2 without a clean round 1"
fresh norep1 "$S"
claim 6 "$W/norep1/$S" s2-crateoltp

echo "### 4. the strict cell fails in round 1: relaxed passes, strict is skipped in round 2"
fresh failstrict "$S"
claim 6 "$W/failstrict/$S" s1-crateoltp STANDIN_FAIL=strict
claim 0 "$W/failstrict/$S" s2-crateoltp

echo "### 5. rows on the wrong version, image or class are refused"
fresh wrongver "$S"
claim 6 "$W/wrongver/$S" s1-crateoltp "STANDIN_BREAK=engine_version=CrateDB 6.4.6"
fresh wrongimg "$S"
claim 6 "$W/wrongimg/$S" s1-crateoltp STANDIN_BREAK=server_image_ref=crate@sha256:old
fresh wrongcls "$S"
claim 6 "$W/wrongcls/$S" s1-crateoltp STANDIN_BREAK=durability_class=relaxed

echo "### 6. the real call (no CMP_LOCAL) on a host that is not the lane: refused before anything runs; an edited folder is refused too"
fresh real "$S"
rc=0
(cd "$W/real/$S" && env OUT=s1-crateoltp bash ./run_ab.sh) >"$W/last.txt" 2>&1 || rc=$?
grep -E '^(REFUSED|RESULT)' "$W/last.txt" || tail -n 5 "$W/last.txt"
if [ "$rc" = 5 ]; then echo "== as expected: refused rc 5"; else
    echo "== UNEXPECTED: rc $rc, expected 5"
    fails=$((fails + 1))
fi
echo "# edited" >>"$W/real/$S/groups.json"
rc=0
(cd "$W/real/$S" && env OUT=s1-crateoltp bash ./run_ab.sh) >"$W/last.txt" 2>&1 || rc=$?
tail -n 2 "$W/last.txt"
if [ "$rc" = 2 ]; then echo "== as expected: sums differ rc 2"; else
    echo "== UNEXPECTED: rc $rc, expected 2"
    fails=$((fails + 1))
fi

echo "### the rows of the clean run"
cat "$W/run/$S"/s?-crateoltp/results/runs_page_*_s?-crateoltp.jsonl >"$W/standin_oltp_rows.jsonl"
wc -l <"$W/standin_oltp_rows.jsonl"
for r in 1 2 3; do (cd "$W/run/$S/s$r-crateoltp/results" && sha256sum --quiet -c ../results.sha256) && echo "results.sha256 ok: s$r-crateoltp"; done
echo "intercepted container calls: $(wc -l <"$W/container-calls.log")"
cut -d' ' -f1,2 "$W/container-calls.log" | sort | uniq -c
echo "### 7. pull.sh: judge, pull, check the rows; the Worker's end records are made up here. Then one claim with foreign CPU is refused"
REPO="$(cd "$NOTES/../../../.." && pwd)"
evidence() { # evidence <claim folder> <foreign cpu of every sample>
    nice -n 19 uv run --no-project python -I - "$1" "$2" <<'PY'
import json, sys
out, busy = sys.argv[1], float(sys.argv[2])
json.dump({"host_lane": "solo", "host_lane_mode": "solo", "cpuset": "0-11", "cpus_allowed": "0-11", "governor_ok": True, "turbo_ok": True, "latency_ok": True,
           "gate_ok": True, "gate_temp_c": 60.0, "foreign_cpu_max": busy, "throttle_ms": 0, "sampled_s": 600.0}, open(out + "/lane-evidence.json", "w"))
open(out + "/lane-samples.jsonl", "w").write("".join(json.dumps({"t": t, "foreign_cpu": busy}) + "\n" for t in range(0, 600, 5)))
PY
}
evidence "$W/run/$M/m1-crsmoke" 0.01
for r in 1 2 3; do evidence "$W/run/$S/s$r-crateoltp" 0.01; done
pull() { # pull <expected rc> <m|s> <L>
    local rc=0
    PULL_STANDIN="$W/run" bash "$NOTES/pull.sh" "$2" "$3" "$REPO" >"$W/last.txt" 2>&1 || rc=$?
    grep -E '^(== judge|RESULT|OK|BAD|verdict|sums ok|PULL|[0-9]+ rows|[0-9]+ problem)' "$W/last.txt" || tail -n 8 "$W/last.txt"
    if [ "$rc" = "$1" ]; then echo "== as expected: pull.sh $2 ended rc $rc"; else
        echo "== UNEXPECTED: pull.sh $2 ended rc $rc, expected $1"
        fails=$((fails + 1))
    fi
}
pull 0 m "$W/pull-m"
pull 0 s "$W/pull-s"
evidence "$W/run/$S/s2-crateoltp" 0.9
pull 1 s "$W/pull-busy"

if [ "$fails" = 0 ]; then echo "REHEARSAL OK"; else
    echo "REHEARSAL FAILED: $fails scenario(s)"
    exit 1
fi
