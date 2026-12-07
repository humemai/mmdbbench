# Laptop compute-only plan with the desktop confined, 15 rounds, pre-registered 2026-11-22 (before any run)

Plan `3d20e361a6b8` (file `laptop-compute15-confined-plan-3d20e361a6b8.json`, sha256 `e3b9756672d25f3035104239acee2e2ee6d4fa1341f7f18ec2b7084f8f1f89ff`), seed 2, made on the laptop on 2026-11-22 with
`humemops worker lanes qualify plan --config ~/.config/controlplane/worker.toml --host laptop --probes cpu,ab --seed 2 --rounds 15 --ladder 3,5,10,15 --out ~/lanes-qual/plan-laptop-compute15-confined-20261122.json`
from main `3e0d49c8e4` of `tae898/humem-ops`. Layout `698f9ff669cd` (the layout in force today; the plans of 2026-11-18 to 11-20 had `ed24c8e5426e`). 10 cases, 15 rounds of 20 runs (300 runs), read at rounds 3, 5, 10 and 15.
Hours ASSUMED: 2.2 h at 3 rounds, 3.6 h at 5, 7.2 h at 10, 10.8 h at 15.

## Question

Do the `compute` class cells (probes `cpu` and `ab`) hold in two compare lanes on the laptop, alone and beside a bulk job, when the desktop is confined to the owner cores 0-3? A PASS gives a laptop record for the classes it proves
(`qualify host-record`), like the mini's. The same question with the desktop open and not confined (plan `97378ee64e76`, 2026-11-21) ended INCONCLUSIVE after 15 rounds: refused runs for foreign load on the lane cores.

## What is different from plan 97378ee64e76

Only the seed (2 instead of 1), the layout hash and so the `plan_sha`. The thresholds, probes, cases, rounds and ladder are the same: band 0.04, margin 0.04, interval inside 0.08, accept at 10 rounds, big ratios outside [0.9, 1.1].
The CONDITION is different, and it is the point of the run: the launcher runs inside `deploy/laptop/confine-desktop.sh --apply` (humem-ops#471, merged as #476) with `CONFINE_CPUS=0-3` and
`--name code --name chrome --name claude`, so the editor, the browser and the Claude session (with every command it starts during the window) run on cores 0-3 only. Cores 0-3 are no lane's cores (solo 4-13, compare1 6,7, compare2 10,11, bulk 12-15).
`0-3` and not the script's default `0-3,12-15`, because the plan has bulk cases and cores 12-15 are the bulk lane.

## Conditions, said plainly (the owner's word of 2026-11-22: "i am barely touching my laptop. so just use it")

- The owner is present and barely uses the laptop. The plan's `away` precondition (the owner away, cores 0-3 carry no owner work) does NOT hold as written: cores 0-3 carry the confined desktop and this session's work.
- This session keeps working during the window (GitHub calls, small scripts, sub-agents), confined to cores 0-3. That is load on the package (heat, turbo budget, the shared L3 and memory bandwidth) that the plan does not model. It is the condition the laptop will really be used in, so the run answers "does the laptop hold two compare lanes for compute work while the owner and a session work on cores 0-3", not "in a quiet window".
- Processes that existed before the window and are not named (a terminal, shells that this session had already started, the compositor) keep their cores. A program started from the desktop launcher during the window is not confined.
- Cores 10-11 (compare2) are declared as used by the Stateloop browser audits (`foreign-compare2`). I told the Stateloop session about the window; if an audit runs anyway, the rounds it touches show as refused or invalid.
- The laptop is on a hotel network (Sapporo) with a DNS override and a lowered Tailscale MTU. Neither touches the probes (they use no network).

## Rules (no change after a run)

- No threshold, case, probe or round is changed after the first run. A change is a new plan with a new `plan_sha`.
- A refused run (foreign load, thermal, any admission reason) writes a `failed` row. It is permanent and is never retried.
- A cell PASSes only with at least 10 valid rounds and at most 10 percent of its rounds invalid. In 15 rounds one invalid round is tolerated, two are not.
- Rungs run in order: rounds 1-3, 4-5, 6-10, 11-15. After each rung the rows are verified and analyzed. The window ends at the first decided verdict (QUALIFIED with at least 10 complete rounds, or NOT QUALIFIED), at 2026-11-23 09:00 KST (no new rung after it), or after round 15.
- If the owner needs the laptop back: `systemctl --user stop lanes-qual-confined-20261122.service` ends the launcher (the timer is re-enabled and the desktop affinities are restored by the two exit paths); if the unit is killed hard, `deploy/laptop/confine-desktop.sh --restore`.

## Honest expectation

The compute cells beside each other and beside a `cpu` bulk job measured 1.000 to 1.009 in the plans of 2026-11-19 and 11-20, so they should PASS if the refusals go away. The `ab` cells beside the `io_heavy` bulk job measured 1.043 to 1.072, outside the band:
I expect that case to FAIL again, which makes the `paired_ab` class NOT QUALIFIED beside io-heavy work and, since #475, a candidate for a recorded bias bound. The session's own load on cores 0-3 may widen the intervals; an INCONCLUSIVE verdict would say so.

## Files

- Launcher: `laptop-compute15-confined-launcher-20261122.sh` (a copy of `laptop-compute15-launcher-20261121.sh`; the diff is the plan path, its sha256, the run directory, the window and the note's name).
- Run directory: `~/lanes-qual/run-laptop-compute15-confined-20261122` (`TONIGHT.log`, `rows.jsonl`, `analysis-after-*.txt`, `DONE`).
- Unit: `lanes-qual-confined-20261122.service` (transient, user).
