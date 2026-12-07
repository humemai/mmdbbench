# DRAFT, not posted: the smaller registration of humemai/mmdbbench#195

Not posted because the kit is not complete (section 8). Text below the line is the comment to post once it is. Numbers come from `spread195.out.txt` (script `spread195.py`, inputs `experiments/results/runs_paper.csv` of main and `STATUS-mini-20261123.txt`, sha256 a0accd5d...).

---

I am writing the rules of the smaller parallel pass down before any of its runs. It starts only after legs L5 and L6 of #164 give a verdict; with no verdict by 2026-12-18 I close this issue and test the method on the new host.

**1. Question.** Does a cell run beside an idle neighbour lane give the same wall time as its solo run, within a bound set from the measured solo spread?

**2. Cells.** Every cell of the solo rows of #114 at the small size whose memory cap is at most 12 GiB and whose median solo wall time is at least 60 s. Shorter cells are left out: their run-to-run spread is several times larger. Cells with a larger cap cannot start on a compare lane.

**3. Lanes.** `compare1` and `compare2` only, so at most two lanes are busy; `compare3` stays idle. A lane runs only a class that the host record admits on it: today every class on `compare1` and compute on `compare2`. Neighbour of a run: idle, or another cell of the list. The schedule is a seeded, balanced permutation written to a file before the first run.

**4. Bound and repeats, fixed by this rule before the first run.** `sigma` is the 75th percentile, over the cells of section 2, of the range of each cell's solo wall times divided by the expected range of that many normal values. The bound is the smallest of 3, 4, 5, 6, 8, and 10 percent at which at most 3 runs per cell and neighbour level pass at least 80 percent of simulated cells with no effect and at most 5 percent of cells with a true shift of twice the bound. The script and its output are posted with the schedule, computed from the #114 rows. On the 26.11.1 solo rows the same rule gives `sigma` 1.99 percent, a bound of 4 percent, and 3 runs per level (6 runs per cell), with a simulated pass rate of 80 percent with no effect and 1 percent at a shift of 8 percent.

**5. Verdict per cell.** Model of the log wall time over the valid runs: intercept (idle neighbour), busy neighbour, lane, and run order. PASS: the idle-neighbour figure over the median solo figure of #114 is within the bound and the half-width of its 95 percent interval is within the bound. FAIL: the whole interval lies outside the bound. UNDECIDED otherwise, and always when the cell's solo runs spread by more than twice the bound or fewer than 2 runs of a level are valid. A resource class passes only if every one of its cells passes.

**6. Drift.** A seeded tenth of the cells also runs solo once before the first parallel run and once after the last. If the median of these anchors over their #114 medians differs from 1 by more than half the bound, the whole pass is UNDECIDED.

**7. Validity and the throttle rule, fixed before any row.** A run is invalid when the throttle time of its lane's cores is above 1 percent of its wall time or cannot be read, when the package was above 70 C at its start after 15 minutes of waiting, when it ran outside its lane's cores, when the lane record shows foreign CPU above 0.25 cores, or when a neighbour scheduled as busy covered less than 95 percent of it. Invalid runs are repeated once, in one top-up stage. If more than 20 percent of the first 40 runs are throttled, I stop the pass and report it. No threshold, cell, order, or analysis step changes between runs.

**Not claimed.** No figure goes on the page. Nothing here says anything about the new host or about cells outside section 2.

---

## 8. What the kit needs before this can be posted (not built)

1. Harness: `experiments/runner.py` takes one host-wide lock (`~/.cache/dbbench-runner.lock`) and uses fixed container names, so a second cell cannot run beside the first. Needed: a lock per lane, container names and ports per lane, and `sweep_orphans` limited to its own lane. A public pull request with tests; opt in by environment so the #114 pass is untouched; merge only after the #114 pass has ended or with a diff check on the rows' code.
2. The cell command for any cell (the `cell_run.py` of #164 knows four cells; generalise it from `make_2611_stages.stage_cells`).
3. Schedule builder (seeded, balanced, class admission), analysis script, smoke on stand-ins in CI.
4. Lane qualification for any non-compute class that is to run anywhere but `compare1`.

## 9. Hours (estimate, not measured)

Comparator cells that fit a lane: 3.5 h of cell time per repetition (comparator rerun plan, 10.56 h over three). ArcadeDB arms: about 1.5 h per repetition is my assumption. So about 5 h per repetition, 30 h of cell time at 6 runs, and about 23 h of wall time on two lanes (a run beside an idle lane holds both), 25 to 35 h with gates and claims. Recompute from the #114 rows before queuing.

## 10. Claims, in order (once the kit exists)

1. smoke (compare1 + compare2, 1 h); 2. solo anchors (solo, about 0.5 h); 3. stages of the schedule, two claims each (compare2 first, compare1 last, `queue_add_many`), each stage at most 6 h; 4. solo anchors again; 5. top-up stage.
