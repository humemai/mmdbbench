#!/usr/bin/env bash
# start_prep.sh: the untimed layer-2 run in the background, through quiet_build on cores 8-13 (CORES.md: never 0-5, 6,7, 14,15). Resumable: rerun it and done steps are skipped.
# KEEP_DB=1: the databases stay for the timed stage (rebuilding costs hours). Cells in ascending size so partial results arrive early; a cell whose data does not exist yet is skipped with a TODO line
# (the 256-d and 768-d cells are prepared by another agent, README "Added dimensions"). NEED_GB / JOB_MEM_GB grow with dim x JVM heap (the 10k x 1536 slice peaked at 4.3 GB RSS). A cell whose prep-<cell>.out ends in ALLDONE is skipped.
# WAIT_PID=<pid>: first wait for that process to end (used when the previous chain's last cell is still running). Writes prep.DONE and removes this job's row from ../../../../CORES.md when every chain ended.
cd "$(dirname "$0")" || exit 1; QB=$PWD/../../../tools/quiet_build.sh; export KEEP_DB=1
[ -n "${WAIT_PID:-}" ] && while kill -0 "$WAIT_PID" 2> /dev/null; do sleep 20; done
for spec in sift128-100000:5:6 dbpedia-openai3-256-100000:5:6 dbpedia-openai3-768-100000:6:8 dbpedia-openai3-1536-100000:8:10; do
  IFS=: read -r cell need cap <<< "$spec"
  grep -q '^ALLDONE' "prep-20261106-$cell.out" 2> /dev/null && continue
  [ -n "${L2_ONLY:-}" ] && case " $L2_ONLY " in *" $cell "*) ;; *) continue;; esac   # L2_ONLY="sift128-100000 dbpedia-openai3-1536-100000": the two decision cells only (2026-10-29)
  [ -e "$HOME/build-scratch/vector-quant-screen/data/$cell/gt.npy" ] || { echo "TODO $cell: data not prepared yet (../prep_data.py), skipped" | tee -a prep-todo.out; continue; }
  HEAVY_CPUS=${HEAVY_CPUS:-8-13} CELLS=$cell NEED_GB=$need JOB_MEM_GB=$cap bash "$QB" bash "$PWD/run_l2.sh" prep > "prep-20261106-$cell.out" 2>&1
done
mkdir -p results/prep; for m in ~/build-scratch/vector-quant-screen/layer2-out-20261106/*/*/*.done; do cat "${m%.done}.log"; done 2> /dev/null | grep -h '^RESULT {' | sed 's/^RESULT //' > results/prep/results.jsonl
sed -i '/vector quant layer 2 (repros/d' ../../../CORES.md
date +%FT%T > prep.DONE
