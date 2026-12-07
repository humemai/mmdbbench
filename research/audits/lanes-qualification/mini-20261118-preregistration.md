# Mini lane qualification, pre-registration (written 2026-11-18 about 15:00 KST, before any run)

- Tool: `humemops worker lanes qualify plan --seed 1` on the mini, deployed main 0c4779b2d3, live profile of `~/.config/humemops/worker.toml` (5 of 5 lanes: solo, compare1, compare2, compare3, bulk; `thermal_gate_c = 70`).
- Plan id `8feabb577dd3`, layout hash `8fd9c1242f5f`; the plan file is `mini-plan-seed1-20261118.json` in this folder, sha256 `329f91b815cb3b44a8d85d52c59b0aa2e280f0843b1c2e4fdb3e13f98bb7de05`.
- Pre-registered thresholds (from the plan, `docs/lanes.md` Qualification): band 0.03, margin 0.03, interval inside 0.06, accept at 10 rounds, big ratios outside [0.9, 1.1]; read at rounds 3, 5 and 10; 60 runs per round, 15 cases, probes cpu, membw, io, ab. Assumed hours: 3 rounds 6.1 h, 5 rounds 10.2 h, 10 rounds 20.4 h.
- A rule changed after a run makes it a new pilot. The preconditions of the plan hold for the whole window: no job outside the plan on the host (no test gates on the mini), turbo off, governor powersave, at least 8 GB available, the package at or below 70 C before every run.
- Start: when the owner says he sleeps (the laptop is then free too); the first read is at round 3.
