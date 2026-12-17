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
| text search | sqlite, T02 aligned | same |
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
