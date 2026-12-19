Kit eload_ab: do loaded E-cores change the P-core timed cells? humemai/mmdbbench#742. Registration: PREREG.md (read it first).
Files: PREREG.md, config.env (pins, the six cells, protocol constants), run_ab.sh (the Worker's entry point, OUT=<label>), eab.py (core sets, one measured run, verdict), SHA256SUMS.
Copy the folder to the host's study root (mini: ~/humem-drill/repros/eload-ab-742-<date>); the Worker starts `bash ./run_ab.sh` with OUT. It refuses when SHA256SUMS differ.

Claims (OUT), in this order:
  build   untimed   clone the harness (4eb02ccf) and humemdb (LOAD_SHA), `cargo fetch`, check the six lanes' stores in MIXED_ROOT (the mixed pass folders, linked read only). 4 cpus, 16 GB, est 0.5 h.
  smoke   untimed   the whole ab on stand-in data at the smallest scale (2 P + 2 E cores), same flags and same validity rules as ab (only data size, a 2 GB cell cap without cgroup scope, and the verdict bars differ); asserts scored rows in every cell. 4 cpus, 16 GB, est 0.5 h. A smoke is not a result.
  ab      TIMED     ABBA of six cells, verdict in results/ab/verdict.md and verdict.json. Whole host (cpu all, claims no `cpus`: the kit pins P and E itself), memory_gb 40 (cell cap 24 + load), est 3 h (about 2 h expected, up to 3 attempts per cell for temperature; no cell run lasts over 15 min).
Run ab only after the mixed pass has left the host and when nothing else is running: the verdict is about an otherwise idle host. Needs HUMEMOPS_RUN_SAMPLES (exit 2 without it).
Exit: 0 PASS (E-cores may take untimed work), 1 a step failed or the verdict is "stay idle", 2 usage / SHA256SUMS / no samples file, 3 no valid block after MAX_ATTEMPTS or, in the first cell, a block invalid for a reason that repeats (stops at once), 6 the E-core load never reached 60% busy, 7 a cell run hit CELL_TIMEOUT_S, 4 precondition (disk, lock, missing mixed folders, no P/E cores), 5 not allowed on all cores.
Host-neutral: P and E core sets come from /sys/devices/cpu_core/cpus and /sys/devices/cpu_atom/cpus; a host without both stops with exit 4.
Records: results/ab/records.jsonl (one line per run), results/ab/*.log (cell and load logs). AB_ROOT (default ~/build-scratch/eload-ab-742) holds the clones, the lane work folders (links) and the lock; nothing is written to /tmp.
Laptop smoke (as run for the PR): AB_LOCAL=1 AB_ROOT=~/build-scratch/eload-smoke OUT=smoke systemd-run --user --scope -p MemoryMax=6G nice -n 10 bash run_ab.sh
Amended 2026-12-19 (PREREG.md section 6): the load is LOAD_LOOPS staggered builds with a measured warm-up, both arms use --allow-foreign and the kit's block checks (E cores busy in B, idle in A, quiet P cores), the text cell is T03 on Cohere, every cell run has a time limit. Unit tests: experiments/test_eload_ab.py.
