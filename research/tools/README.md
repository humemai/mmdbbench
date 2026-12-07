# Scoring and gating scripts

Scripts that the rules in [`../rules/`](../rules/) refer to. They read a host's noise samples and a study's timed pairs and decide which pairs count.

| script | what it does |
|---|---|
| `ab.py`, `test_ab.py` | Scores an A/B pair study: drops pairs overlapped by other benchmark load, throttled or started hot, then reports the ratio with an interval and a sign test, or "weak" when too wide to decide. |
| `laptop_noise.py`, `test_laptop_noise.py` | The noise sampler: a JSON line every 5 seconds with load, throttle counters and neighbours, read by the scorer. |
| `timed_idle.py`, `test_timed_idle.py` | Checks that no busy process runs in the cores of a timed study. |
| `pin_check.py`, `test_pin_check.py` | Checks that the wheels, jars and pull requests a queued study names did not move while it waited. |
| `numcheck.py`, `score_outliers.py`, `post1_identity_check.py`, `mem_guard.py`, `check_timed_runners.sh` | Check numbers in a text against their source, list outlier pairs, compare two builds for identity, guard memory for a job, and lint timed-runner scripts. |

The tests run in CI by [`test-research-tools.yml`](../../.github/workflows/test-research-tools.yml). By hand: `cd research/tools && uv run --no-project --with pytest python -I test_ab.py`. Paths in the scripts that point to a private home directory or to queue files of the original host are historical; the tests use temporary directories.
