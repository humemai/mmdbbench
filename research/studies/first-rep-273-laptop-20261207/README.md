# First repetition slower than repetitions 2 and 3: which cause (humemai/mmdbbench#273)

Pre-registered before any run of this kit. Refs #273, rule T9 of `docs/preregistration-draft.md` (repetition 1 stays in the cell, the printed value is the median, a cell where repetition 1 is more than twice the median of repetitions 2 and 3 carries a mark), `experiments/first_rep_check.py`.

## Question

On the committed 2026-11 rows `first_rep_check.py` marks 34 of 1,450 cell-metrics (2.3 percent), on 12 of 45 backends. `flagged.tsv` is that list, produced by `uv run --no-project --with pandas python first_rep_check.py results/runs_paper.csv` logic on `experiments/results/runs_paper.csv` (the same key columns and the same threshold of 2). The rows do not say whether the cause is a cold cache, a first-run code or template build, or an engine configuration. This kit reruns the cheapest flagged cell family with the cache state recorded per repetition and the settings listed, so the three can be told apart. It decides nothing about whether repetition 1 stays in the row: T9 already did, before this kit, and this kit changes no figure.

## The cells

The flagged `e2` cells of `arcadedb_e2_server` (`flagged.tsv`: scale `e2`, `retrieval`, `filtered`, `hybrid` and their `warm_` variants, ratios 5.3 to 7.9) are the only flagged cells that run in about a minute on the laptop with a package and one container. Two engines that `flagged.tsv` does not mark run the same cell as controls, so the same rule reads every engine:

| arm | what | evictable files |
|---|---|---|
| `arcadedb_e2_server` | the e2 cell against the ArcadeDB release image (pinned by digest in `config.env`), a fresh container for every repetition, the benchmark's own HTTP client | none reachable: the image's files belong to the Docker daemon. This arm runs conditions `U` and `W` only |
| `arcadedb_e2` | embedded, `arcadedb-jvm` wheel | the installed distributions `arcadedb-jvm` (with its bundled runtime) and `numpy` |
| `duckdb_e2` | embedded DuckDB with `vss` | the installed distributions `duckdb`, `numpy`, `pyarrow` |

The larger flagged cells (`l2` `sf10`, `l1tpc` `tpch10`, `l3d` `deep10m`) need the benchmark host and are not in this kit; what this kit finds is a candidate cause for them, not a proof about them.

## Conditions, per arm and block

Every repetition is a fresh process (and for the served arm a fresh container), as in the published rows. Three repetitions per run.

| condition | what happens before repetition 1 | between repetitions |
|---|---|---|
| `U` unprimed | the engine's files are evicted from the page cache once (`experiments/pagecache.py`, which fails the run if a page survives); the served arm is only started | nothing |
| `W` primed | one untimed run of the same cell, in its own process, not counted | nothing |
| `E` evicted | one untimed prime run | the engine's files are evicted before every repetition, including the first |

Three blocks, the order of the conditions rotated (`U W E`, `W E U`, `E U W`), so no condition always follows the same neighbour. A block is 3 repetitions of each condition for each arm.

## What is recorded per repetition (`rep_<arm>_<block>_<cond>_<n>.json`)

The residency of the engine's files (resident pages over pages, by `mincore`) before the run, after the eviction and after the run; the p50 of the cell's retrieval, filtered and hybrid steps and their warm variants; the settings that reach the process (heap, durability, client, server host, JVM option variables), the cpu list, load average, scaling governor, turbo state and transparent huge pages of the host, and the available memory. `settings_server.json` holds the container's environment and host configuration. `row_*.json` are the unchanged rows of the cell.

## Rules for reading (fixed now)

The ratio is repetition 1 over the median of repetitions 2 and 3, per metric, as T9. The threshold is 2 (T9). A level comparison of `E` against `W` flags a cold-cache effect when the median over metrics and blocks of (median of the repetitions of `E`) over (median of the repetitions of `W`) is above 1.5.

| reading | rule |
|---|---|
| the effect does not reproduce here | the largest median-over-blocks ratio of `U` is at or below 2 for the arm |
| engine or process state, not the host | the ratio of `W` is above 2 as well: repetition 1 is slow even on a primed host, so the cause is inside the process or in the engine's configuration (the next kit varies the setting, the same for every engine) |
| cold cache | `U` above 2, `W` at or below 2, and `E` level over `W` level above 1.5 |
| first-run state of the host that eviction does not recreate (a first use of the code or the image) | `U` above 2, `W` at or below 2, and the `E` level not above 1.5 |

The served arm has no `E`: its two possible readings are "does not reproduce", "process state" and "first use of the image", and it cannot be called a cold-cache effect by this kit. `score.py` prints the tables and the reading. If an engine setting turns out to be the cause, the setting rule of the pre-registration applies to every engine alike.

## Run

One claim, on a timed lane without a cell class (the arms run one after the other; about an hour on the laptop): `OUT=main`, `OUT=smoke` for one block of one repetition that is never a result. `bash ./run_ab.sh` needs `uv` and `docker`; it clones the repository at the commit of `config.env`. Scoring by hand: `uv run --no-project python -I score.py out/main`.
