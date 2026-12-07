#!/usr/bin/env bash
# land_demo.sh <throwaway worktree of main> <store tar of a landing> <pulled b4 crate claims> <stand-in transaction rows> <work folder that does not exist>
# The landing's CrateDB step on the laptop, twice, on the row store of the 11-15 landing: once with the 6.4.7 analytics rows only (what the
# comparator rerun alone gives) and once with the transaction rows beside them (this kit). Rows: the pulled analytics rows of rounds 1 and 2 are
# real, round 3 is a copy of round 2, the transaction rows are the stand-in's relabelled 6.4.6 rows. It resets and rewrites experiments/ of the
# worktree it is given, which must be detached and under ~/build-scratch. Nothing is applied to a real store or site.
set -euo pipefail
WT="$(cd "$1" && pwd)"
STORE="$(realpath "$2")"
PULLED="$(cd "$3" && pwd)"
OLTP="$(realpath "$4")"
W="$5"
NOTES="$(cd "$(dirname "$0")/.." && pwd)"
case "$WT" in
"$HOME"/build-scratch/cmp-crate-oltp-*) ;;
*)
    echo "refusing: $WT is not a throwaway worktree of this kit" >&2
    exit 2
    ;;
esac
test "$(git -C "$WT" rev-parse --abbrev-ref HEAD)" = HEAD
test ! -e "$W"
mkdir -p "$W/site"
W="$(cd "$W" && pwd)"
export PYTHONDONTWRITEBYTECODE=1
git -C "$HOME/repos/humemai/humem.ai" archive HEAD src | tar -x -C "$W/site"
echo "main at $(git -C "$WT" rev-parse --short=10 HEAD), site sources at $(git -C "$HOME/repos/humemai/humem.ai" rev-parse --short=10 HEAD)"
PY=(nice -n 19 uv run --project "$WT" --group publish python)

"${PY[@]}" - "$PULLED" "$W/analytics.jsonl" <<'EOF'
import glob, json, sys
rows = [json.loads(x) for p in sorted(glob.glob(sys.argv[1] + "/s*-crate/results/runs_page_*.jsonl")) for x in open(p) if x.strip()]
assert sorted(r["rep"] for r in rows) == [1, 2], [r["rep"] for r in rows]
third = dict(max(rows, key=lambda r: r["rep"]), rep=3, ts_utc="2026-11-27T23:59:00+00:00")
third["run_id"] = "standin_" + third["run_id"]
open(sys.argv[2], "w").write("".join(json.dumps(r) + "\n" for r in [*rows, third]))
print("analytics rows: 2 measured, 1 stand-in")
EOF
cat "$W/analytics.jsonl" "$OLTP" >"$W/both.jsonl"

for v in analytics both; do
    echo
    echo "################ cmp_rows_check.py: $v"
    rc=0
    (cd "$WT" && "${PY[@]}" "$NOTES/../../landing-rehearsal-20261127/cmp_rows_check.py" experiments "$W/$v.jsonl") || rc=$?
    echo "rc $rc"
done
echo
echo "################ rows_check.py on the stand-in transaction rows (run before the landing, against the 6.4.6 freeze)"
rc=0
(cd "$WT" && "${PY[@]}" "$NOTES/rows_check.py" experiments "$OLTP") >"$W/rows_check.txt" || rc=$?
grep -E '^(BAD|OK|[0-9]+ rows|[0-9]+ problem)' "$W/rows_check.txt" || true
echo "rc $rc"

for v in ${DEMO_VARIANTS:-baseline analytics both}; do
    echo
    echo "################ landing step: $v"
    git -C "$WT" checkout -q -- experiments
    git -C "$WT" clean -qfdx -- experiments
    tar -C "$WT/experiments/results" -xzf "$STORE" runs.jsonl dense_mp5_a3a5d1245 dense_mp5_small_a3a5d1245
    if [ "$v" != baseline ]; then
        (cd "$WT" && "${PY[@]}" experiments/merge_campaign.py --from-file "$W/$v.jsonl" --apply) >"$W/merge-$v.txt" 2>&1
        grep -E '^(already|incoming|cells superseded|appended|REFUSING)' "$W/merge-$v.txt"
    fi
    rc=0
    (cd "$WT" && env BENCH_ENGINE_COMMIT=a3a5d1245 BENCH_COMPARATOR_PIN=e85469273,a3a5d1245 BENCH_ONLY_LANES=e2,l1tpc,l2,l3d \
        BENCH_MP_ARMS=fp32,arcsrv,arango,duckvss,ladybug,mongo,pgvector,qdrant,redis,sqlitevec \
        "${PY[@]}" experiments/refresh_web_page.py --no-build --site "$W/site") >"$W/refresh-$v.txt" 2>&1 || rc=$?
    grep -E '^  [a-z_]+_(check|gates) +(ok|FAIL)|^  landing_gates|FAIL |refusing to publish|page asks for' "$W/refresh-$v.txt" || tail -n 20 "$W/refresh-$v.txt"
    echo "refresh_web_page.py rc $rc"
    if [ -f "$WT/experiments/results/web_benchmarks.json" ]; then
        cp "$WT/experiments/results/web_benchmarks.json" "$W/payload-$v.json"
        echo "-- version_consistency_check.py on this payload"
        rc=0
        (cd "$WT" && "${PY[@]}" experiments/version_consistency_check.py "$W/payload-$v.json") >"$W/version-$v.txt" 2>&1 || rc=$?
        cat "$W/version-$v.txt" | sed "s#$W/##"
        echo "rc $rc"
        "${PY[@]}" - "$W/payload-$v.json" <<'EOF'
import collections, json, sys
got = collections.defaultdict(set)
def walk(node, table):
    if isinstance(node, dict):
        table = node.get("id", table) if "entries" in node else table
        if str(node.get("backend", "")).startswith("CrateDB") and node.get("version_name"):
            got[(table, node.get("size_class"))].add((node["version_name"], str(node.get("workload") or node.get("durability") or "")))
        for v in node.values():
            walk(v, table)
    elif isinstance(node, list):
        for v in node:
            walk(v, table)
walk(json.load(open(sys.argv[1])), None)
for k, v in sorted(got.items(), key=str):
    names = collections.Counter(x[0] for x in v)
    print(f"  CrateDB on the page: table {k[0]}, size {k[1]}: {', '.join(sorted(names))}")
EOF
    fi
done
git -C "$WT" checkout -q -- experiments
git -C "$WT" clean -qfdx -- experiments
echo
echo "done; the worktree is reset"
