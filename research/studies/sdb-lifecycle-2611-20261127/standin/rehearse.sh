#!/usr/bin/env bash
# rehearse.sh <built folder of build_and_copy.sh> <October rows file> <work folder that does not exist>
# The stand-in dry run of the two study folders on the laptop. Every claim is started as the Worker starts it (`bash ./run_ab.sh` with OUT and the
# HUMEM_HOST_* variables), through the real cell_driver.py and the real runner.main() of the frozen tree; standin_runner.py replaces the cell itself.
# No container program is started and nothing is measured. Exit 0 when every scenario ends as expected.
set -euo pipefail
BUILT="$(cd "$1" && pwd)"
TEMPLATE="$(realpath "$2")"
W="$3"
NOTES="$(cd "$(dirname "$0")/.." && pwd)"
test ! -e "$W"
mkdir -p "$W/bin" "$W/lcdb"
W="$(cd "$W" && pwd)"
study_of() { nice -n 19 uv run --no-project python -I -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$NOTES/studies.json" "$1"; }
S="$(study_of s)"
M="$(study_of m)"
ln -s "$(uv python find 3.14)" "$W/bin/python3"
export PATH="$W/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
EXPECTED=lc100k/vector,lc1m/graph # the cells October ended over this stage's cap
fails=0

fresh() { # fresh <name> <study>: a copy of a built folder
    mkdir -p "$W/$1"
    cp -a "$BUILT/$2" "$W/$1/$2"
    (cd "$W/$1/$2" && sha256sum --quiet -c SHA256SUMS)
}

claim() { # claim <expected rc> <study dir> <OUT> [extra VAR=value ...]: one claim in the stand-in
    local want="$1" dir="$2" out="$3" rc=0
    shift 3
    (cd "$dir" && env OUT="$out" HUMEM_HOST_LANE=solo HUMEM_HOST_CPUS=0-11 HUMEM_HOST_MEMORY_GB=24 CMP_LOCAL=1 CMP_LOCAL_CPUS=0-11 \
        BENCH_LC_ITERS=1 BENCH_LC_MODES=clean CMP_FAKE_ENGINE="python3 $NOTES/standin/standin_runner.py" STANDIN_TEMPLATE="$TEMPLATE" \
        STANDIN_CALLS="$W/container-calls.log" STANDIN_LCDB="$W/lcdb" "$@" bash ./run_ab.sh) >"$W/last.txt" 2>&1 || rc=$?
    grep -E '^(FAIL|TIMEOUT|RESULT|REFUSED)|^SKIP' "$W/last.txt" || grep -E '^(OUT|round|group)' "$W/last.txt" || tail -n 5 "$W/last.txt"
    if [ "$rc" = "$want" ]; then
        echo "== as expected: $out ended rc $rc"
    else
        echo "== UNEXPECTED: $out ended rc $rc, expected $want"
        fails=$((fails + 1))
    fi
}

echo "### 1. the queue in order: smoke, then rounds 1 to 3, the two cells October ended over the cap ending at the cap"
echo "# (the unit here also carries BENCH_LC_ITERS=1 and BENCH_LC_MODES=clean, which must not reach a cell)"
fresh run "$M"
fresh run "$S"
claim 0 "$W/run/$M" m1-sdbsmoke
claim 7 "$W/run/$S" s1-sdblife STANDIN_TIMEOUT=$EXPECTED STANDIN_CELLS="$W/cells.tsv"
for r in 2 3; do claim 0 "$W/run/$S" "s$r-sdblife" STANDIN_TIMEOUT=$EXPECTED STANDIN_CELLS="$W/cells.tsv"; done

echo "### 2. the claims ran exactly what the generator's own stage scripts run"
mkdir -p "$W/stages" "$W/dummy"
wheel="$W/dummy/arcadedb_jvm-26.11.1-py3-none-manylinux_2_28_x86_64.whl" # a stand-in file: the generator only hashes it
echo stand-in >"$wheel"
(cd "$BUILT/$S" && set -a && . ./config.env && set +a && cd repo/experiments &&
    BENCH_STAGE_REPO='$HOME/rerun-wt/surreal' ARCADEDB_WHEEL="$wheel" ARCADEDB_SERVER_IMAGE="$CMP_ARCADEDB_SERVER_IMAGE" ARCADEDB_ENGINE_COMMIT="$CMP_CHAIN_PIN" \
        nice -n 19 uv run --no-project python make_2611_stages.py --profile final-small --engines surrealdb --lanes lifecycle --sizes small \
        --harness-sha "$COMMIT" --repstate-dir "$W/repstate" --id-prefix qSL --after none --status-file none --out "$W/stages") >"$W/generate.txt" 2>&1 ||
    { tail -n 20 "$W/generate.txt"; exit 1; }
grep -E '^  qSL' "$W/generate.txt"
for f in "$W"/stages/*.sh; do bash -n "$f" && echo "bash -n ok: ${f##*/}"; done
rc=0
nice -n 19 uv run --no-project python -I "$NOTES/standin/stage_equiv.py" "$W/stages" "$W/cells.tsv" "$EXPECTED" || rc=$?
if [ "$rc" != 0 ]; then
    echo "== UNEXPECTED: the claims differ from the stage"
    fails=$((fails + 1))
fi

echo "### 3. a label that is not this study's"
claim 2 "$W/run/$S" m1-sdbsmoke
claim 2 "$W/run/$S" s1-nothing

echo "### 4. round 2 without a round 1"
fresh norep1 "$S"
claim 6 "$W/norep1/$S" s2-sdblife

echo "### 5. a cell not expected to: lc100k doc_idx10 ends at the cap in round 1; lc1m of it is skipped then and in round 2, which ends clean"
fresh early "$S"
claim 7 "$W/early/$S" s1-sdblife STANDIN_TIMEOUT=$EXPECTED,lc100k/doc_idx10
claim 0 "$W/early/$S" s2-sdblife STANDIN_TIMEOUT=$EXPECTED,lc100k/doc_idx10
claim 0 "$W/early/$S" s3-sdblife STANDIN_TIMEOUT=$EXPECTED,lc100k/doc_idx10
rc=0
nice -n 19 uv run --no-project python -I "$NOTES/rows_check.py" "$W/early/$S"/s?-sdblife/results/runs_page_*_s?-sdblife.jsonl >"$W/early-rows.txt" 2>&1 || rc=$?
grep -E '^(BAD|WARN|CENSORED|LEFT|OK|[0-9]+ rows|[0-9]+ problem)' "$W/early-rows.txt"
if [ "$rc" = 0 ]; then echo "== as expected: rows_check accepts the cells the run left out"; else
    echo "== UNEXPECTED: rows_check ended rc $rc"
    fails=$((fails + 1))
fi

echo "### 6. a failure in round 1: the claim fails, round 2 skips the cell"
fresh failed "$S"
claim 6 "$W/failed/$S" s1-sdblife STANDIN_TIMEOUT=$EXPECTED STANDIN_FAIL=lc10k/doc
claim 0 "$W/failed/$S" s2-sdblife STANDIN_TIMEOUT=$EXPECTED

echo "### 7. rows with the wrong iterations, version, image or class are refused (smoke)"
for b in lc_iters=3 "engine_version=surrealdb-embedded:2.3.9 (sdk 1.0.0)" image=dbbench:other durability_class=strict; do
    fresh "wrong-${b%%=*}" "$M"
    claim 6 "$W/wrong-${b%%=*}/$M" m1-sdbsmoke "STANDIN_BREAK=$b" >"$W/wrong.txt"
    grep -E '^(==|RESULT)' "$W/wrong.txt"
    grep -m1 -oE '(lc_iters|engine_version|image|durability_class) is .*' "$W/wrong.txt" | cut -c1-120
done

echo "### 8. the real call (no CMP_LOCAL) on a host that is not the lane: refused before anything runs; an edited folder is refused too"
fresh real "$S"
rc=0
(cd "$W/real/$S" && env OUT=s1-sdblife bash ./run_ab.sh) >"$W/last.txt" 2>&1 || rc=$?
grep -E '^(REFUSED|RESULT)' "$W/last.txt" || tail -n 5 "$W/last.txt"
if [ "$rc" = 5 ]; then echo "== as expected: refused rc 5"; else
    echo "== UNEXPECTED: rc $rc, expected 5"
    fails=$((fails + 1))
fi
echo "# edited" >>"$W/real/$S/groups.json"
rc=0
(cd "$W/real/$S" && env OUT=s1-sdblife bash ./run_ab.sh) >"$W/last.txt" 2>&1 || rc=$?
tail -n 2 "$W/last.txt"
if [ "$rc" = 2 ]; then echo "== as expected: sums differ rc 2"; else
    echo "== UNEXPECTED: rc $rc, expected 2"
    fails=$((fails + 1))
fi

echo "### the rows of the clean run"
cat "$W/run/$S"/s?-sdblife/results/runs_page_*_s?-sdblife.jsonl | wc -l
for r in 1 2 3; do (cd "$W/run/$S/s$r-sdblife/results" && sha256sum --quiet -c ../results.sha256) && echo "results.sha256 ok: s$r-sdblife"; done
echo "intercepted container calls: $(wc -l <"$W/container-calls.log")"
cut -d' ' -f1,2 "$W/container-calls.log" | sort | uniq -c

echo "### 9. pull.sh: judge, pull, check the rows; the Worker's end records are made up here. Then one claim with foreign CPU, and one changed row"
evidence() { # evidence <claim folder> <foreign cpu of every sample>
    nice -n 19 uv run --no-project python -I - "$1" "$2" <<'PY'
import json, sys
out, busy = sys.argv[1], float(sys.argv[2])
json.dump({"host_lane": "solo", "host_lane_mode": "solo", "cpuset": "0-11", "cpus_allowed": "0-11", "governor_ok": True, "turbo_ok": True, "latency_ok": True,
           "gate_ok": True, "gate_temp_c": 60.0, "foreign_cpu_max": busy, "throttle_ms": 0, "sampled_s": 600.0}, open(out + "/lane-evidence.json", "w"))
open(out + "/lane-samples.jsonl", "w").write("".join(json.dumps({"t": t, "foreign_cpu": busy}) + "\n" for t in range(0, 600, 5)))
PY
}
evidence "$W/run/$M/m1-sdbsmoke" 0.01
for r in 1 2 3; do evidence "$W/run/$S/s$r-sdblife" 0.01; done
pull() { # pull <expected rc> <m|s> <L>
    local rc=0
    PULL_STANDIN="$W/run" bash "$NOTES/pull.sh" "$2" "$3" >"$W/last-pull-$(basename "$3").txt" 2>&1 || rc=$?
    grep -E '^(== judge|RESULT|OK|BAD|WARN|CENSORED|LEFT|verdict|sums ok|PULL|[0-9]+ rows|[0-9]+ problem)' "$W/last-pull-$(basename "$3").txt" || tail -n 8 "$W/last-pull-$(basename "$3").txt"
    if [ "$rc" = "$1" ]; then echo "== as expected: pull.sh $2 ended rc $rc"; else
        echo "== UNEXPECTED: pull.sh $2 ended rc $rc, expected $1"
        fails=$((fails + 1))
    fi
}
pull 0 m "$W/pull-m"
pull 0 s "$W/pull-s"
evidence "$W/run/$S/s2-sdblife" 0.9
pull 1 s "$W/pull-busy"
evidence "$W/run/$S/s2-sdblife" 0.01
rows="$(echo "$W/run/$S"/s3-sdblife/results/runs_page_*_s3-sdblife.jsonl)"
nice -n 19 uv run --no-project python -I - "$rows" <<'PY'
import json, sys
p = sys.argv[1]
rows = [json.loads(x) for x in open(p)]
hit = next(r for r in rows if (r["scale"], r["workload"]) == ("lc10k", "doc"))
hit["res_lifecycle_read_digest"] = "0000000000000000"
open(p, "w").write("".join(json.dumps(r) + "\n" for r in rows))
PY
(cd "$W/run/$S/s3-sdblife/results" && sha256sum -- * >../results.sha256)
pull 1 s "$W/pull-answer"

if [ "$fails" = 0 ]; then echo "REHEARSAL OK"; else
    echo "REHEARSAL FAILED: $fails scenario(s)"
    exit 1
fi
