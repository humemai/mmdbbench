#!/usr/bin/env bash
# mmland_rehearse.sh N: a fresh scratch landing of the 26.12.1 small rows with stand-ins, in a new worktree mmland-reh$N. Removes nothing,
# reads no host, publishes nothing (the "site" is a scratch folder). Exit status is refresh_web_page.py's.
set -euo pipefail
N=${1:?usage: mmland_rehearse.sh N}
S=$(cd "$(dirname "$0")" && pwd)
T=$HOME/build-scratch/mmland-reh$N
I=$HOME/build-scratch/mmland-reh-in
W=$I/in$N
K=$HOME/repos/humemai/mmdbbench/.notes/bench/landing-rehearsal-20261127
test ! -e "$T"
test ! -e "$W"
git -C "$HOME/repos/humemai/mmdbbench" worktree add -q --detach "$T" origin/main
tar -C "$T/experiments/results" -xzf "$K/store/landing-store-20261115.tar.gz" runs.jsonl dense_mp5_a3a5d1245 dense_mp5_small_a3a5d1245
cd "$T"
export PYTHONDONTWRITEBYTECODE=1
run() { nice -n 19 taskset -c 4-11 "$@"; }
run uv sync -q --group publish
run .venv/bin/python -I "$S/mmland_standins.py" "$T" "$I/dress" "$S/p164/cmp-s/cmp-small-2612-s-20261125-b4" "$HOME/build-scratch/crateoltp-landing-20261128/claims" "$W"
run .venv/bin/python "$K/five-lanes/standins_native.py" "$T" "$W"
cat "$W/cmp_rows.jsonl" "$W/split_rows.jsonl" > "$W/all_rows.jsonl"
run .venv/bin/python experiments/merge_campaign.py --from-file "$W/all_rows.jsonl" --apply > "$W/merge.log" 2>&1
grep -E '^appended' "$W/merge.log"
run .venv/bin/python -c '
import sys
sys.path.insert(0, "experiments")
import land_stage
w = sys.argv[1]
land_stage.apply_overlay_merge([f"old:a3a5d1245:{w}/old", f"jvm:c0ffee261:{w}/new"], ["fp32@old", "arcsrv@old"], "c0ffee261", large_pin="a3a5d1245")
' "$W"
run .venv/bin/python -I "$S/mmland_cmp_overlay.py" "$T" "$W"
rc=0
BENCH_ENGINE_COMMIT=c0ffee261 BENCH_LARGE_ENGINE_COMMIT=a3a5d1245 BENCH_COMPARATOR_PIN=e85469273,a3a5d1245 \
    BENCH_MP_ARMS=fp32,arcsrv,arango,duckvss,ladybug,mongo,pgvector,qdrant,redis,sqlitevec \
    run timeout 900 .venv/bin/python experiments/refresh_web_page.py --no-build --site "$I/site" > "$I/refresh$N.log" 2>&1 || rc=$?
grep -E '^  (equivalence|resource|provenance|fairness|page|version|landing)[a-z_]* +(ok|FAIL)|refusing' "$I/refresh$N.log" | cut -c1-260
echo "refresh exit $rc (log $I/refresh$N.log)"
exit "$rc"
