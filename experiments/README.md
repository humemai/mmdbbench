# Experiments

The code, the pins and the documents of MMDBBench: one directory per lane, the mixed pass over them (`mixed_pass.py`), the page builder (`run_payload.py`, `page_build.py`), and standalone studies. [PROVENANCE.md](PROVENANCE.md) says where the files that came from the old repository came from.

## Documents

| Document | What it holds |
| --- | --- |
| [FAIRNESS.md](FAIRNESS.md) | what "the same thing" means for a comparison, what may differ, and what is checked mechanically |
| [COMPARATORS.md](COMPARATORS.md) | the databases that run, their pinned images and versions |
| [PAGE-SPEC-v2.md](PAGE-SPEC-v2.md) | what the results page shows and how it is built from a run |
| [QUANTIZATION.md](QUANTIZATION.md) | what each vector engine ships and which quantization arms the page runs |

## Running the tests

The harness has its own unit tests. They need no Docker, no data and no benchmark host: they fake docker and read the fixtures in this directory. From this directory:

```
uv run --no-project --with pytest --with numpy --with pandas --with pyarrow --with requests python -m pytest -q -rs -p no:cacheprovider .
```

`.github/workflows/test-experiments.yml` runs the same command on every change under `experiments/`. `.github/workflows/adapter-smoke.yml` runs every adapter of the lane kits against its engine in Docker on tiny stand-in data and checks each cell's answer against the lane's expected answer (no timing; `adapter_ci.py` decides the jobs from the engine registries, every night and on a pull request for the lanes whose files changed). `.github/workflows/lint-experiments.yml` runs the checks that need no test run on the same changes (the pins agreeing across files, the PREREG marker counts, the coverage list; see [tools/CHECKS.md](tools/CHECKS.md)), and `.github/workflows/live-page-links.yml` asks every link of the live page once a day. `test_moved_paths.py` checks that every module imports and that every file the code names exists in this layout.

## Studies

The first study that lives here, [sql-corpus](sql-corpus/README.md), is independent of the harness. So is [vector_crash](vector_crash/README.md), two correctness studies of the vector index (`kill -9` at controlled points, and concurrent writers and readers during a rebuild; humemai/mmdbbench#107), published with their rules before any run.
