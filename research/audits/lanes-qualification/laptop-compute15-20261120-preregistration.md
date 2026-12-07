# Laptop compute-only plan, 15 rounds, pre-registered 2026-11-20 (before any run)

Plan `97378ee64e76` (file `laptop-compute15-plan-97378ee64e76.json`, sha256 `36205fbc4dd4a45fe8fb5ce7028fc36782aa9357c3821fa76c829d186645e86e`), seed 1, made on the laptop on 2026-11-20 with
`humemops worker lanes qualify plan --config ~/.config/controlplane/worker.toml --host laptop --probes cpu,ab --seed 1 --rounds 15 --ladder 3,5,10,15 --out ~/lanes-qual/plan-laptop-compute15-20261120.json`
from main `a584aae058` of `tae898/humem-ops`. Layout `ed24c8e5426e` (the layout of plans `1fd0c539d23d` and `74525772ec9b`). 10 cases, 15 rounds of 20 runs (300 runs), read at rounds 3, 5, 10 and 15.
Hours ASSUMED: 2.2 h at 3 rounds, 3.6 h at 5, 7.2 h at 10, 10.8 h at 15.

## Question

Do the `compute` class cells (probes `cpu` and `ab`) hold in two compare lanes on the laptop, alone and beside a `cpu` bulk job, in the owner's normal desktop conditions? A PASS gives a laptop record for the `compute` class
(`qualify host-record ... --class compute`), like the mini's pilot of 2026-11-19. The all-probes plan `1fd0c539d23d` read NOT QUALIFIED at 10 of 10 rounds (memory bandwidth and the disk are shared).

## Thresholds

Equal to plan `74525772ec9b`: band 0.04, margin 0.04, interval inside 0.08, accept at 10 rounds, big ratios outside [0.9, 1.1], gate_ok fraction at least 0.9, invalid-round fraction at most 0.1, bootstrap 10000 resamples with seed 1.
The two plans differ only in `rounds` (15 instead of 10), the ladder (3,5,10,15 instead of 3,5,10), the hours (a rung at 15 rounds of 10.8 h is added, and the cap is 10.8 h instead of 7.2 h) and so `plan_sha`. The first 10 rounds, the cases, the probes and the layout are the same. This was checked by diffing the two JSON files: five differences, all of these.

## Rules (no change after a run)

- No threshold, case, probe or round is changed after the first run. A change is a new plan with a new `plan_sha`.
- A refused run (foreign load, thermal, any admission reason) writes a `failed` row. It is permanent and is never retried.
- A cell PASSes only with at least 10 valid rounds and at most 10 percent of its rounds invalid (`invalid / (valid + invalid)`). In 15 rounds one invalid round is tolerated (1/15 = 0.067), two are not (2/15 = 0.133).
- Rungs run in order: rounds 1-3, 4-5, 6-10, 11-15. After each rung the rows are verified and analyzed. The window ends at the first decided verdict (QUALIFIED with at least 10 complete rounds, or NOT QUALIFIED), at 09:00 KST (no new rung after it), or after round 15.

## Why 15 rounds

Plan `74525772ec9b` (10 rounds, file `laptop-compute-plan-74525772ec9b.json`, sha256 `c82af318048038de3926e76109a6345a1fc76d55ff894df4d43c4a3adb9e1c56`) is superseded and was never run.
In the last laptop plan about 6 percent of runs (7 of 120) were refused for foreign load on the lane cores with the desktop open. With 10 rounds one refused run leaves 9 valid rounds, so the cell cannot PASS and the plan cannot end in QUALIFIED.
With 15 rounds one invalid round per cell is tolerated. Only the number of rounds and the ladder change, so this is a new pilot, declared before its first run.

## Conditions: the owner's decision of 2026-11-20

The desktop stays open and the owner uses the laptop normally (VS Code, Chrome, btop, later his own use). Nothing is closed and nobody waits for apps to close. This replaces the plan of the earlier note
(`laptop-compute-20261120-preregistration.md`: window named by the owner, apps closed, quiet flag set, launch from the mini over ssh), which is not used.
The run therefore answers whether the laptop stays qualified in normal use, not only in a quiet window.

## Honest expectation

A clean PASS is unlikely. At a refusal rate of 6 percent per run, a single cell has at most one invalid round in 15 with a chance of about 0.77 (0.94^15 + 15 x 0.06 x 0.94^14). Several cells must all pass (the all-compare and the bulk-cpu case each have four, and they share runs),
so the chance of a clean PASS is roughly one in four at best. The likely verdict is INCONCLUSIVE with the invalid rounds listed. That also answers the question: the laptop does not hold the two compare lanes in normal use, and the list of invalid rounds says which foreign load did it.
A FAIL of a cell by a real ratio (outside 1 +- 0.04 on the whole interval) is a result too and ends the window early.

## Launch

The mini cannot ssh into the laptop (the tailnet policy forbids it). A detached transient systemd user unit starts the run at a fixed time: `qual-compute15-20261121` at 2026-11-21 00:30 KST, running
`~/lanes-qual/tonight_compute15_20261121.sh` (a bash launcher, kept next to the plan). The launcher checks the plan sha256 against this note, `worker status` (drive off), the night queue service and the run lock;
disables `laptop-night-queue.timer` for the window and re-enables it in an EXIT trap; runs the four rungs into `~/lanes-qual/run-laptop-compute15-20261121`; and writes `TONIGHT.log`, one `analysis-after-<round>.json` per rung and a final `DONE` file with the verdict.
A rung that exits 1 with failed rows only (refused runs) goes on, because refusals are part of the plan. A rung that stops (`STOPPED:`), cannot start, or passes its dead-man (the rung's hours plus 30 minutes) ends the launcher.
Kill switch of a running run: `touch ~/.local/state/controlplane/worker/lanes/STOP` (and `STOP.<lane>` for one lane); remove it afterwards.

## Start-time deviation (2026-11-20 20:25 KST)

The owner said he does not use the laptop for the next 12 hours, so the run was started at 20:25 KST instead of the armed 00:30 KST (the armed transient timer was stopped; the launcher was started by `systemd-run --user --unit=qual-compute15-20261121` with only `TONIGHT_NOT_BEFORE` set to `2026-11-20 20:00`, the launcher's own window variable). Nothing else changed: same launcher file (sha256 31e20526...), same plan (sha256 36205fbc...), same rungs, same `NOT_AFTER` 2026-11-21 09:00 KST. Reason: the 0.72 h per round plan ends about 07:25 KST when started now, inside the owner's away window; started at 00:30 it would end about 11:30 and overlap his use of the laptop. Memory is not a constraint: the probes fit L2 cache or a 16 MiB table, the plan floor is 8 GB, 15 GiB was available. The notes cleanup (tiers 1 and 2) and the second backup push were kept out of the run window on purpose.

## Restart (2026-11-20 20:28 KST)

The first start (20:25:48) was stopped after 3 runs, before any analysis: runs 1 and 2 were refused for foreign load (0.3 cores on the lane) because a copy agent of the parent session was reading and hashing files on the laptop at the same moment. Each refusal is a permanent failed row, which would have used the one-invalid-round tolerance of those cells for nothing the plan is about. The aborted attempt is kept untouched as `~/lanes-qual/run-laptop-compute15-20261121-aborted-20261120-2028` (3 rows, DONE verdict none, exit 143) and is not part of the evidence. The run restarts under the original run directory name once the laptop has no parent-session job left. Same plan, same launcher, same rungs.
