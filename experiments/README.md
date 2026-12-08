# Experiments

The code, the pins and the documents behind the published MMDBBench results.

This directory was filled in steps, so that each step was one pull request that a reader could compare with its origin:

1. The method documents and [PROVENANCE.md](PROVENANCE.md), which says where every file came from and which commit of the origin measured which rows.
2. The harness, copied verbatim at one commit of its origin.
3. The edits that make it work from this layout, and a test workflow.

## Documents

| Document | What it holds |
| --- | --- |
| [PROTOCOL.md](PROTOCOL.md) | how the harness must be operated; every rule names what enforces it |
| [FAIRNESS.md](FAIRNESS.md) | what "the same thing" means for a comparison, what may differ, and what is checked mechanically |
| [COMPARATORS.md](COMPARATORS.md) | the engines compared against ArcadeDB, their pinned images and versions |
| [PAGE-SPEC-v2.md](PAGE-SPEC-v2.md) | what the results page shows and how it is built from a run |
| [PAGE-SPEC.md](PAGE-SPEC.md) | the rules of the cells of run 26.12 (the older page spec) |
| [PUBLISHING.md](PUBLISHING.md) | how the frozen rows get onto the project page |
| [READING-RESULTS.md](READING-RESULTS.md) | how to read the results without misreading them |
| [QUANTIZATION.md](QUANTIZATION.md) | what each vector engine ships and which quantization arms the page runs |
| [RENAME-MAP.md](RENAME-MAP.md) | every lane, table, size and backend id as it is today, the name proposed for it, and where it is written; nothing is renamed yet |

## Running the tests

The harness has its own unit tests. They need no Docker, no data and no benchmark host: they fake docker and read the fixtures in this directory. From this directory:

```
uv run --no-project --with pytest --with numpy --with pandas --with pyarrow --with requests python -m pytest -q -rs -p no:cacheprovider .
```

`.github/workflows/test-experiments.yml` runs the same command on every change under `experiments/`. `.github/workflows/adapter-smoke.yml` runs every adapter of the lane kits against its engine in Docker on tiny stand-in data and checks each cell's answer against the lane's expected answer (no timing; `adapter_ci.py` decides the jobs from the engine registries, every night and on a pull request for the lanes whose files changed). `.github/workflows/lint-experiments.yml` runs the checks that need no test run on the same changes (one version per engine in each size, the pins agreeing across files, the PREREG marker counts, the page payload lint; see [tools/CHECKS.md](tools/CHECKS.md)), and `.github/workflows/live-page-links.yml` asks every link of the live page once a day. `test_moved_paths.py` checks that every module imports and that every file the code names exists in this layout. `.github/workflows/quant-screen.yml` runs the vector quantization screen of #106 (recall and counters of NONE, INT8, BINARY, PQ, NVQ and BQ at 128 and 768 dimensions, Java and Python layers, with an A/A arm; every Monday, by dispatch, and a smoke on a pull request; see [quant_screen/README.md](quant_screen/README.md)).

## Paths that stay as they are

The benchmark host ran its stages from a checkout of the old repository, `humemai/arcadedb-embedded-python` (now archived), and stages already generated still say so; they are records and are not edited. The landing defaults name this repository: `BENCH_LAND_REMOTE` in `land_stage.py` and `--remote` in `merge_campaign.py` default to `~/repos/humemai/mmdbbench/experiments/results` (and its `runs.jsonl`) on the host `BENCH_LAND_HOST` (default `mini`). A stage generated before the host switched wrote its rows into `benchmarks/experiments/results` of the old checkout, and landing those rows takes that path in `BENCH_LAND_REMOTE` or `--remote`. Two places are left as they are on purpose:

- `tools/merge_fourarm_rows.py` and its test: `BENCH_FOURARM_RESULTS` defaults to `benchmarks/experiments/results`, the layout of the four-arm worktrees on the host, which are checkouts of the old repository
- `queue_lint.py` and its test, which match the host's own stage processes by their command line

The stage scripts that `make_2611_stages.py` and `make_post1_rerun_stages.py` write name a checkout of this repository: `REPO` is `BENCH_STAGE_REPO` at generation, default `$HOME/repos/humemai/mmdbbench`, and the harness is `$REPO/experiments`. The pinned wheel is read from `$BINDINGS_REPO/bindings/python/dist`, with `BINDINGS_REPO` defaulting to the stage's `REPO`. `stage_drafts_2611.sha256` pins the drafts and is regenerated with `python3 test_stage_generator_2611.py --rewrite`.

A rerun of the ArcadeDB chains on a later release keeps the instrument and names three things of its own, because the host still holds the first pass's (#126). `--go-marker PATH` is the gate file of the chain: the default one, `$HOME/conf/go-arcadedb-2611`, is refused with another `--arcadedb-release`. `--id-prefix` is checked against `--status-file`: a prefix whose stage ids already have `ALL-DONE` lines there is refused. `--harness-sha <40 hex>` says the stages run from a worktree of this repository pinned at that commit, which `BENCH_STAGE_REPO` names: they check `HEAD` instead of pulling, and the pair install creates the worktree's own wheel directory, `$BINDINGS_REPO/bindings/python/dist`, instead of archiving another release's. The rows of such a chain are in the worktree's own `experiments/results`; `tools/merge_fourarm_rows.py` reads them when `BENCH_FOURARM_PULL` names the worktrees and `BENCH_FOURARM_RESULTS` is `experiments/results`. `test_stage_generator_rerun.py` covers the three arguments. The rerun on 26.12.1 is the small size of every table (#114): `--sizes small` keeps the scales whose class in `size_classes.SIZE_CLASS` is small or extra, and `--profile final-small` is the lanes of `--profile full --second-list` at the small sizes without the int8 dense and `nocompact` sparse arms, and it also stages the server restart table and the e4 decomposition, which no other profile does (#137); it refuses `--sizes all`. `test_stage_generator_sizes.py` covers the sizes and the profile (#136), `test_stage_generator_restart_e4.py` the two new lanes (#137), and CAMPAIGN.md, section "Next campaign (26.12.1 final numbers)", has the call.

`build_c25_wheel.sh` and `verify_pair_c25.sh` need `BINDINGS_REPO`, the checkout that holds `bindings/python`, because the engine bindings are not in this repository. `CAMPAIGN.md`, the runbook of the host, is in this directory, so the four tests that read it run.

The first study that lives here, [sql-corpus](sql-corpus/README.md), is independent of the harness. So is [vector_crash](vector_crash/README.md), two correctness studies of the vector index (`kill -9` at controlled points, and concurrent writers and readers during a rebuild; humemai/mmdbbench#107), published with their rules before any run.
