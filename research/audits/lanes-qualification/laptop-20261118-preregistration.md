# Laptop lane qualification, pre-registration (written 2026-11-18 23:15 KST, before any run)

- Tool: `humemops worker lanes qualify plan --seed 1` on the laptop, deployed main aee42adf42, live profile of `~/.config/controlplane/worker.toml` (4 of 4 lanes: solo, compare1, compare2, bulk; `thermal_gate_c = 70`, `expect_turbo = true`, `expect_governor = "powersave"`).
- Plan id `1fd0c539d23d`, layout hash `ed24c8e5426e`; the plan file is `laptop-plan-seed1-20261118.json` in this folder, sha256 `ecc6ff563a75899d3a3d1d8ef37fc5a8bb87acfb01dbbf146b9dcb1e9814a1f2`.
- Pre-registered thresholds (from the plan): band 0.04, margin 0.04, interval inside 0.08, accept at 10 rounds, big ratios outside [0.9, 1.1]; read at rounds 3, 5 and 10; 40 runs per round, 10 cases. Assumed hours: 3 rounds 4.1 h, 5 rounds 6.8 h, 10 rounds 13.6 h.
- Window: the owner said at 2026-11-18 about 23:10 KST that the laptop is entirely mine for 8 hours (memory, cores, everything). The owner's apps (the desktop session and this Claude session) still run on the laptop and are NOT part of the plan: a deviation of the precondition `plan-only` and `away` (the owner's cores 0-3 carry the session, the desktop may use any core). The A/A noise band of the plan is what shows its cost; a round that shows it is read with that in mind and not dropped. `foreign-compare2` (other work on cores 10-11): agreed by the owner's word, no other work is started.
- Turbo is on (no_turbo 0), governor powersave, package 43 C, 21 GB available at the start.
- A rule changed after a run makes it a new pilot.
