# Registration: do loaded E-cores change the P-core timed cells? (humemai/mmdbbench#742)

Written before any run of the study. The kit is `experiments/eload_ab/`; the bars below are fixed by it (`eab.py analyze`), and a change to them after a run is a new registration.

## 1. Question

Timed cells run on the P-cores only (decision of 2026-12-12), so the E-cores idle during a timed pass. May untimed work use the E-cores beside timed cells? That holds only if a loaded E-core cluster does not change what the P-core cells measure on the same host (shared heat, power budget, memory bandwidth).

## 2. Arms and cells

| Arm | P-cores | E-cores |
|---|---|---|
| A | one cell of the mixed pass, solo, pinned to all P-cores | idle |
| B | the same cell | an untimed job: a from-scratch `cargo build --release` of humemdb at the pinned commit, in a loop, niced, pinned to all E-cores |

Core sets are read from `/sys/devices/cpu_core/cpus` and `/sys/devices/cpu_atom/cpus`. Six cells, one per modality, run through the lane's own `solo` command at the mixed pass's harness commit (`4eb02ccf`), `--reps 1`, with the stores and forms of the mixed pass linked read only. The time of a run is the cell's own `exec_t1 - exec_t0` of its valid scored row.

| Modality | Cell | Why this cell |
|---|---|---|
| table | sqlite, TPC-H q01 | calibration row of the mixed pass: 65 s, cgroup peak 282 MiB |
| document | sqlite, D09 | calibration row: 47 s, cgroup peak 5.2 GiB |
| key-value | sqlite, workload C, 1 client | calibration row: 149 s, cgroup peak 4.0 GiB |
| time series | duckdb, single-groupby-1-1-12 | in-process engine; the lane's calibration rows are not on the host, the cap of one cell (24 GB) bounds it |
| text search | sqlite, T03 aligned on the Cohere text set (T02 on BEIR NQ before the amendment of section 6) | same; solo run well under 3 minutes |
| graph | duckdb, G06 | same |

Vector and lifecycle are not in the six (their drivers are not `solo`-shaped lane CLIs of the same kind); the six cover the lanes whose rows the mixed pass reads from one CLI family. A cell that does not fit its 24 GB cap voids its block and shows in the record; it is replaced, never kept.

## 3. Protocol

- Order per cell: A, B, B, A (ABBA), one block. Each run starts after the package temperature (hwmon `coretemp`, Package id 0) is at most `COOL_MAX_C` (55 C), waiting up to 900 s.
- The start temperature of a run is read after that cool-down and before arm B's load starts, so both arms start from the same state. The four start temperatures of a block must lie within 5 C of each other.
- Arm B: the load starts after the cool-down, runs 45 s, then the cell starts. The load runs until the cell ends. It counts only if the E-cores' mean busy share over the cell is at least 0.5 and the load was alive at the end.
- A block that is not valid (a run without a valid scored row, start temperatures over 5 C apart, a timed-out cool-down, an unloaded arm B) runs again, at most 3 attempts; without a valid block the cell is NO VALID BLOCK and the verdict is "stay idle" (exit 3).
- Per run the kit records: cell time, package temperature (start, mean and max over the cell), throttle share, P and E busy shares (`/proc/stat` over the cell), the harness's own row.
- Throttle share: `throttle_ms` of `$HUMEMOPS_RUN_SAMPLES` (the Worker's live samples, cumulative), read from the last sample before the cell and the first sample at or after its end; share = delta of `throttle_ms` over the time between those two samples. The Worker writes about one sample a minute, so a share is a coarse reading for a cell of a minute or two; the reading is the same for both arms. A timed claim without the samples file stops with exit 2.
- Nothing else runs on the host during the `ab` claim (whole host). The kit takes its own lock and its own work folder.

## 4. Bars (decision rule of #742)

Let `A1, A2` be the two arm A times of a cell and `B1, B2` the two arm B times.

- A/A spread `s = |A1 - A2| / mean(A)`.
- Time bar: `|mean(B) - mean(A)| / mean(A) <= max(s, 2%)`. The 2% floor is the resolution of one pair of runs: two A runs can agree by chance far below the noise the host shows between blocks.
- Throttle bar: the throttle share of arm B (mean of its two runs) is not higher than that of arm A.
- A cell passes when both bars hold. The study passes when all six cells pass and six cells counted.

Outcome. Pass: E-cores may take untimed work beside timed cells (the result goes into `docs/decisions.md`). Fail or NO VALID BLOCK in any cell: E-cores stay idle during timed passes (the result goes into `docs/decisions.md` too). The result of the host the study ran on bounds that host only; a host that throttles under all-core load is the hardest case.

## 5. What this does not claim

One host, one load (a Rust build), one block per cell. A pass says the P-core cells did not move by more than their own repeat noise under that load; it does not cover a load that is heavier on memory bandwidth than a build, and a decision for other loads needs its own arm B.

## 6. Amendment of 2026-12-19 (written before any valid data exists)

The first timed run on the mini (2026-12-19) could not give a verdict and no number of it is used. Of the four cells that ran, none had a valid arm B block: the E cores were busy 19 to 41% of the time (the rule needs 50%), and the harness voided every arm B run as `INVALID foreign CPU`. The text search cell ran for about an hour without finishing one run. The smoke had passed because it used `--allow-foreign` and a zero E-core limit. The bars of section 4 (time bar, throttle bar, the six cells) are unchanged. What changes is how a block becomes valid, so that a valid block means what section 1 asks.

1. Load of arm B (replaces the single build loop of sections 2 and 3). `LOAD_LOOPS` (3) from-scratch release builds of humemdb at the pinned commit, each in its own target folder and in a loop, started `LOAD_STAGGER_S` (20 s) apart, niced, pinned to the E cores, in one memory scope of `MEM_GB_LOAD` (8 GB). One build alone has long serial steps; staggered builds fill each other's gaps. Still a Rust build, still untimed work of the kind that would be packed on the E cores.
2. Warm-up (replaces the fixed 45 s). The cell starts only after the E cores were measured busy at 60% or more in 10 one-second windows in a row. If that does not happen within 600 s, the claim stops with exit 6 and a message, and no cell is run.
3. Validity of a block (section 3). Every arm B run: E-core mean busy share at least 0.5 over the cell and the load alive at its end (unchanged). New: every arm A run: E-core mean busy share at most 0.05. Both arms: processes outside the cell (read per process from `/proc`, by last cpu) used at most 0.25 cores on the P cores on average over the cell. A run with no valid scored row, a cell over its time limit, a spread of start temperatures over 5 C and a timed-out cool-down still void the block.
4. Same flags in both arms and in the smoke, `--allow-foreign` included. The harness's foreign-CPU judge (more than 0.5 cores used outside the claimed cores, and any foreign container) is off in the `solo` command at the pinned harness commit; that is the only thing the flag changes there. It was not needed for the verdict: the harness still voids a run for an error, differing settings or a wrong answer, and it still writes `foreign_cores_mean` to the row (the kit copies it into its record). The E-core load is foreign CPU on purpose, and the kit's own rule above takes its place for the P cores, where it matters.
5. Time limit. A cell run over `CELL_TIMEOUT_S` (900 s) is killed with its processes and the claim stops (exit 7). The longest cell is about 150 s alone.
6. Stop early. If the first block of the first cell is not valid for a reason that repeats (anything but start temperature or cool-down), the claim stops at once (exit 3) instead of retrying every cell. A temperature reason is retried up to `MAX_ATTEMPTS` (3) as before.
7. Text search cell (replaces the row of section 2). `T03.aligned` on the Cohere text set (1 million rows, sqlite): an AND of two tokens, 100 bindings, top 10, run as 1 cold and 3 timed executions of each binding and then checked against the expected sets. `T02` on BEIR NQ is 3,452 queries, each an OR of all its tokens over 2.68 million passages, plus a top-100 pass for the relevance score; it ran about an hour. T03 does 35 times fewer bindings, each far cheaper, and has no relevance pass. The mixed pass holds the NQ store only, so `build` makes the Cohere store itself from the raw Cohere text (`TEXT_DATA`, read in place), with the lane's own CLI at the pinned harness commit (`make-inputs --adopt`, `prepare`, `load`, `qualify`, sqlite, aligned, profile small), under the kit's own folder; the mixed pass folder is never written.
8. Smoke. The smoke runs the same flags and the same rules as the timed run. It differs in data size (stand-in data, two cores of each type), the cell's memory cap (2 GB, no cgroup scope per run) and in what the pass bars of the verdict mean (not enforced on stand-in data).

This amendment is the registration for the next timed run; a further change after a run is a new registration.
