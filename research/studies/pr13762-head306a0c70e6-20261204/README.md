<!-- REMOVE WHEN: ArcadeData/arcadedb#13762 is closed. -->
# pr13762-head306a0c70e6: does the read-once gain of PR #13762 hold on its new head (2026-12-04)

Pre-registration: this file is written before any run of the kit (the builds of the two new jars are not runs). Rules are changed only by a new study (rule 11).

Question. On 2026-11-29 I timed the head `99587e8213` of ArcadeData/arcadedb#13762 against its base `185333f068`: openCypher `count(*)` and `sum()` over an indexed range took 0.69 to 0.73 of the base time (`../pr13762-range-once-20261129`, comment on the PR). After that, a maintainer (robfrank) pushed `fe337cb752` (the deciding read hands its rows to the step through a consumer, the `ThreadLocal` hand-off is gone) and `306a0c70e6` (documents the batch size, SKIP handed-over rows), and the head now also merges main (`c4776f0636`, 179 files of main between `185333f068` and `cc06931563`). Both pushes touch `NodeIndexRangeScan` and `CypherExecutionPlan`, the measured path. Does the earlier gain hold on `306a0c70e6`?

## Arms

| label | commit | role |
|---|---|---|
| `base0` | `185333f0680eaa4a96d285cb63875d57aed3f263` | the first timing's base (library already built, jar sha256 `c012e3d4...` in `../pr13762-range-once-20261129/build.txt`) |
| `main` | `cc06931563c577e5b12b191cfdbacb4fe8dcb86d` | the main commit the PR head merged in: head minus main is the PR's own change (3 files, `git diff cc06931563 306a0c70e6`) |
| `mainZ` | the same jar as `main` | A/A control |
| `head` | `306a0c70e655bb8c018edc63bf5342d7d50ea011` | PR head under test |

Why `main` is the primary reference and not `base0`: the head contains 179 files of other main changes since `185333f068`, so head against `base0` mixes the PR with them. Head against `base0` is still reported (the question as first asked), and `main` against `base0` is timed as context; if that ratio is outside [0.97, 1.03] for a figure, head against `base0` is not read for that figure.

Every library is `~/build-scratch/jars-964f2838e1/arcadedb-lib` with only the engine jar replaced (`BUILD-INFO.txt` beside each); `main` and `head` are built by `build_arms.sh` (docker Maven, `-DskipTests`, cores 12-15, nice 19, `buildNumber` stamp checked in the jar), and the sha256 of every engine jar is pinned in `arms.lock`.

## Workload

`CypherRangeRead.java`, the program of #13761 and of the first timing (copied unchanged from `../regr-confirm-7b587f73bf-20261129`): 200,000 vertices with an index on `a`, filter `a < 1000` (911 vertices match), four queries: openCypher `count(*)`, `sum(v.b)`, `RETURN v.a`, SQL `count(*)`. Per run one fresh JVM: 10 warm-up batches then 15 timed batches of 300 calls, the figure is the median batch in microseconds per query. Temurin 25 (`-XX:+UseCompactObjectHeaders`) and 21 (the same images as the first timing), `-Xmx2g`, container cap 3 GB, cores 6,7, nice 0.

## Stages and rules (written before any timed run)

| stage | ref (A) | test (B) | purpose |
|---|---|---|---|
| `aa-j25`, `aa-j21` | `main` | `mainZ` | A/A control |
| `hvm-j25`, `hvm-j21` | `main` | `head` | the claim |
| `hvb-j25`, `hvb-j21` | `base0` | `head` | the first question |
| `mvb-j25` | `base0` | `main` | context |

| # | rule |
|---|---|
| 1 | A unit is one round of the two arms of a stage, run back to back: `ref` then `test` on even rounds, `test` then `ref` on odd ones. The value of a figure is microseconds per query. Ratio = test / ref (above 1 means the test arm is slower). |
| 2 | Rounds 0..9 per stage, round 0 dropped. While a stage has fewer than 7 clean pairs for a keyed figure, two more rounds, up to round 15. No round starts after `NIGHT_DEADLINE` (6 h from the start). |
| 3 | Gates before every run: `night_gate` (quiet and thermal gates of the sweep). One timed study at a time: `laptop-timed.lock` exclusive, a 2-cpu lane, the lane check refuses when another lane or job is busy (exit 6). |
| 4 | Clean pairs: `ab.py` (the lab's `tools/ab.py`) with the laptop noise log drops a pair when the two runs start more than 5 C apart, differ by more than 1 point in core-throttled share, or either overlapped other benchmark load or a noisy sample; any collision with a second timed job makes the figure not read. The ratio is the median of the paired ratios with the bootstrap 95 percent interval. The same rule as the first timing (`score_confirm.py` and `ab.py`), which needed at least 7 clean pairs. |
| 5 | Control per JDK is VALID only if, for `cypher-count` and `cypher-sum` of `aa-jJ`, there are at least 7 clean pairs, the median ratio is within [0.97, 1.03] and the interval holds 1.0. If it is INVALID, no reading is posted for that JDK. `cypher-rows` and `sql-count` of the control are reported as information. |
| 6 | Label per JDK from `hvm`, on `cypher-count` and `cypher-sum` together (each with at least 7 clean pairs, else `NOT READ`): `HOLDS` if both 95 percent intervals end below 0.80 (the head takes at most four fifths of the time of main; the first timing was 0.69 to 0.73); `REDUCED` if both end below 1.0 but not `HOLDS`; `NOT SHOWN` if an interval reaches 1.0 or more. "The earlier gain holds" is said only for `HOLDS` on both JDKs. |
| 7 | Validity before the label. INVALID, report nothing: the answers (rows and last value per query) differ between any two runs of any arm, or a run fails to print its figures. Failed runs are kept on disk with their reason. |
| 8 | `cypher-rows` and `sql-count` (which the first timing showed unchanged, 0.98 to 1.01) are reported for every stage and never decide a label. |
| 9 | Reported: per arm the median, minimum and maximum of rounds 1 and later (before `ab.py` drops pairs) and the core throttle of the runs. All numbers are made by `analyze.py` from the result files, never typed. |
| 10 | Not established by this study: which part of the head's change makes any difference, the `fe337cb752` and `306a0c70e6` effects separately (the head is timed once, not each push), concurrency, other sizes, other hosts. |
| 11 | One unchanged rerun (`OUT=main-r2`) is allowed when a label is `NOT READ` or a control is INVALID; nothing is combined across runs. A change of a pin, program or rule after any timed run (not the smoke) is a new study with its own README written first. |

## Run

- Study `pr13762-head306a0c70e6-20261204`, `OUT=smoke` (stage `hvm-j25` only, rounds 0..2, a set-up check and never a result) then `OUT=main` after it, laptop lane `compare1`, no cell class, `memory_gb` 4. The Worker starts `bash ./run_ab.sh`; the guard, the pins check (`SHA256SUMS`, `arms.lock`) and the throttle record are those of `../rwbisect-1527488fb5-20261201` (copied).
- Results: `<out>/analysis.txt` (made by `analyze.py`), `<out>/SUMMARY.md` (made by `score_bisect.py`), `<out>/<stage>-jdk<J>/` runs, `<out>/env.txt`.
- Build and pins: `flock ~/build-scratch/heavy-N.lock flock -s -w 600 ~/build-scratch/laptop-timed.lock nice -n 19 taskset -c 12-15 bash build_arms.sh` (never while a timed study runs).
- Expected: about 40 s per pair plus gates, 9 to 15 rounds, 7 stages: about 1.5 to 2.5 hours.

## Amendments before the first main run

(none yet)
