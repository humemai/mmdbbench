# Laptop compute-only plan, pre-registered 2026-11-20 (before any run)

Plan `74525772ec9b` (file `laptop-compute-plan-74525772ec9b.json`, sha256 `c82af318048038de3926e76109a6345a1fc76d55ff894df4d43c4a3adb9e1c56`), made on the laptop with
`humemops worker lanes qualify plan --config ~/.config/controlplane/worker.toml --host laptop --probes cpu,ab --seed 1 --out ...` from main `6a1138e726`.
Layout `ed24c8e5426e` (the layout of plan `1fd0c539d23d`). 10 cases, 10 rounds of 20 runs, read at rounds 3, 5 and 10, thresholds band 0.04, margin 0.04, interval inside 0.08.
Hours ASSUMED: 2.2 h at 3 rounds, 3.6 h at 5, 7.2 h at 10.

Question: do the `compute` class cells (probes `cpu` and `ab`) hold in two compare lanes, alone or beside a cpu bulk job, on the laptop? A Q1 PASS would give a laptop record for the `compute` class
(`qualify host-record ... --class compute`), like the mini's pilot of 2026-11-19. The all-probes plan `1fd0c539d23d` read NOT QUALIFIED at 10 of 10 rounds (memory bandwidth and the disk are shared).

Rules (unchanged from the other plans): no change of thresholds after a run; a refused run writes a `failed` row that is never retried; a PASS needs 10 valid rounds of every cell, so ONE refusal for foreign load leaves that cell UNDECIDED.
The refusal rate of plan `1fd0c539d23d` was 7 of 120 runs in its third start with the desktop open (lane-cores load sample of 2026-11-20: VS Code, the agent session, Chrome, btop, waybar above the 0.25 core limit).
So this plan runs only in a window the owner names, with VS Code, btop and Chrome closed, the launch from the mini over ssh, and the quiet flag set. Not started yet.
Cases beside `bw_heavy` and `io_heavy` bulk are in the plan (they are "refused today" by admission) and are run by the kit's start path as in plan `1fd0c539d23d`.
