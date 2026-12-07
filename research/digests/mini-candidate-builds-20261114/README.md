<!-- REMOVE WHEN: post4 is released (or abandoned) and the mini is no longer shared with the campaign. PREPARED 2026-11-14 (`date` read), NOT RUN: nothing in this folder has run on the mini; no Docker ran on the laptop (the dry run uses a fake docker). -->
# Candidate builds and tests of the post4 branches on the mini (kit)

The owner's idea, 2026-11-14: "mini can help with post4 development". The ten draft PRs ArcadeData/arcadedb-python #389 to #398 (branches `perf/388-*`, all from the tag `26.11.1.post3`, list in DECISIONS #334) wait on a crowded GitHub runner pool (about ten PR runs at once, the native image build about 100 minutes there; draft PRs also skip CI's platform matrix until marked ready). This kit builds each branch's wheels and runs its tests on the mini, with Docker, in idle windows, so that the first Java compile errors and the first test results come back in minutes, not hours. It is a BULK job in the vocabulary of DECISIONS #338: untimed, it never runs beside a solo cell or a compare lane.

## 1. What the read-only look at the mini found (2026-11-14, ssh alias `mini`)

| fact | consequence for the kit |
|---|---|
| a campaign cell was running (`cli-l1tpc_arcadedb_embedded_oltp_tpch10_r3` container, `l1_tpc.py` ... tpch10) | the guard refuses now; the kit cannot start before the solo reruns end (late tonight) |
| `~/repos/humemai/arcadedb-embedded-python` on the mini is the ENGINE fork (origin humemai/arcadedb-embedded-python), not the bindings repo; no checkout of ArcadeData/arcadedb-python exists there | the kit makes its own bare mirror `~/cand-builds/repo.git` (`cand.sh fetch`, HTTPS, public repo) and takes worktrees from it; no checkout of the owner is touched |
| no `unzip`, no `uv` on the non-login PATH (it is `~/.local/bin/uv`, 0.12.3), system `python3` 3.14.4, `~/.local/bin/python3.11` and `python3.12`, `taskset`, `setsid`, `flock`, `rsync`, `objdump`, `curl` present | `cand.sh` puts `~/.local/bin` on PATH and reads wheels with Python's zipfile (`candlib.py wheel`), never `unzip` |
| images present: `arcadedata/arcadedb:26.11.1` (Id 22a049898f34..., the pinned post2/post3 engine image), `eclipse-temurin:25-jdk`, `python:3.12-slim`. Missing: `quay.io/pypa/manylinux_2_28_x86_64`, GraalVM 25.4.4.1.1, any Maven repository | `cand.sh fetch` downloads the two (sha256 of the GraalVM tarball taken from the repo's `select_native_matrix.py`); the builds fetch the rest (section 5) |
| 61 GB RAM (51 GB available with the cell running), 20 CPUs, 1.6 TB free, docker 29.7.2, user cgroup controllers `cpu memory pids`, `~/ab-lanes` not deployed, turbo off | memory floor and slots below; `systemd-run --user --scope` caps the host test stages |

## 2. Decided versus assumed

| item | status | where |
|---|---|---|
| bulk class, refuse beside a solo cell or a compare lane, bulk cpuset E cores 12-17 | DECIDED (DECISIONS #338, the owner's brief) | `candlib.py guard`, `CAND_CPU_SLOTS` |
| guard = the lane kit's `lanes.py guard()` byte for byte (campaign stages, runner.py, post3 and cratedb drivers, go-file waiters, any docker container) plus: a compare lane (`lanes.py run`, `watch`, `noise` process) and the kill switch files | DECIDED (reuse, owner's brief); the two additions are MY DESIGN, needed because the lane kit's guard skips its own workers | `candlib.py kit_guard` |
| our own containers are named `cand-<branch>-<sha10>-*` and filtered out of the guard's `docker ps`, so a build does not refuse its own next stage; they DO make the lane kit refuse to start lanes (any container refuses) | MY DESIGN | `docker_ps_filtered.sh` |
| kill switch files: `~/cand-builds/STOP` (all), `<job dir>/STOP` (one), and the lane kit's `~/ab-lanes/STOP` also refuses (the campaign side may touch it to clear the host) | pattern DECIDED (lane kit); honouring `ab-lanes/STOP` is MY PROPOSAL (D3) | guard |
| dead-man deadline: `CAND_UNTIL` mandatory, at most 14 h ahead, no stage starts after it, the watcher kills everything at deadline + 30 min | DECIDED (lane kit pattern) | `cand.sh need_until`, `candlib.py watch` |
| the watcher re-runs the guard every 5 s during a job and kills the job's whole SESSION (not only its process group: `timeout` starts a new group, found in the dry run) and its `cand-*` containers | DECIDED (lane kit: refusal while running); session kill is a fix found here | `candlib.py watch` |
| memory: per-stage reservation (JVM build 6, native build 16, JVM tests 8, native tests 8 GiB), start refused when MemAvailable minus the reservations of running stages is below the stage plus a 12 GiB floor, watcher stops below 6 GiB; host stages run in `systemd-run --user --scope -p MemoryMax=<reserve>G -p MemorySwapMax=0`, the native build in `docker run -m 16g` | reservations are ASSUMED (native: logged peak RSS 13.0 GiB at the 2026-11-01 build and `-m 16g` of the laptop script; the others are guesses, the dry run cannot measure them); the scope is UNTESTED here (laptop has no cgroup delegation in the dry run; `cand.sh check` tests it on the mini) | `candlib.py admit` |
| one job at a time by default (one slot `12-17`); more slots (`CAND_CPU_SLOTS="12-14 15-17"`) run concurrent single-branch jobs only while the memory rule allows | MY DESIGN | `candlib.py admit` |
| the build is CI's: `scripts/build.sh linux/amd64 3.12` for the JVM wheel, the workflow's `docker run` of `native/scripts/build-image.sh` in manylinux_2_28 (MARCH=compatibility, XMX and container read from the branch's own `select_native_matrix.py`), `build_wheel.py`, auditwheel, jvector, twine, name and version gates, the glibc 2.28 smoke | DECIDED (the laptop's `build_candidate.sh`, which passed on 2026-11-14, copied; the matrix values are read, not typed) | `cand.sh build_jvm`, `build_native` |
| engine pinned to the post2/post3 one (image digest, `buildNumber` a3a5d12457 checked in the JVM wheel's engine jar and in `libarcadedb.so`) | DECIDED (laptop script) | |
| native image only when the branch changes Java under `native/` (`src`, `pom.xml`, `scripts`); `CAND_NATIVE=always|never` overrides | DECIDED (owner's brief). Read from the PR file lists 2026-11-14: ALL TEN branches change `native/src/main/java` AND `src/java`, so all ten get both wheels | `candlib.py plan` |
| tests: changed test files on every wheel that collects them (`select_tests.py`, the laptop's), then the FULL suite by side: JVM = `pytest tests/` on the JVM wheel with its `[test]` extra and the two skip guards of test-jvm.yml; native = `parity_wheel.py` with the dependency list and awk gate of test-native.yml; `both` = both | DECIDED (laptop `test_candidate.sh`, CI's commands) | `cand.sh run_tests` |
| side per branch (queue file column): #391 #392 #395 #396 jvm, #390 #389 #398 #393 #397 native, #394 both | MY READING of the PR titles | `queue-post4.txt` |
| priority order: #391, #390 (paper), then #392, #389, #398, #393, #394 (ranks of issue #388), then #395, #396, #397 | DECIDED (DECISIONS #334 ranks; owner's brief for the first two) | `queue-post4.txt` |
| version `26.11.1.post4.dev0` (A.B.C.postN.devN) for all candidates; each branch has its own folder | MY CHOICE (the laptop used `...post3.dev0`); not accepted by `check_version.py` or the plan job's regex, never a release input | `CAND_VERSION` |
| Python: 3.12 only by default (CI's native PR leg; one of the four JVM legs); `CAND_PYTHONS="3.11 3.12"` adds legs. 3.13 and 3.14 are not installed for uv on the mini and downloads are off | MY DEFAULT | |
| mini slowdown against the laptop (tests x3.0 and builds x4.0 on E 12-17, x1.5 and x2.0 on the wide set) | ASSUMED, never measured (E cores at 1.8 GHz max against the laptop's 4+ GHz cores) | `estimate.py` |

## 3. Design in one page

- `cand.sh` (bash) drives; `candlib.py` (Python, run as `python3 -I`) does the parts bash does badly: the guard (it imports the lane kit's `lanes.py`, a byte-identical copy beside it, and calls `guard()`), admission, the watcher, wheel inspection without unzip, junit and parity parsing, the first compile error, RESULT.json, the table.
- A job = one branch at one sha. `cand.sh build|test|run BRANCH[@SHA]`: guard and deadline checks first (a refused start writes nothing), then `git fetch origin +refs/heads/BRANCH:refs/cand/heads/BRANCH` into the bare mirror, `git worktree add --detach ~/cand-builds/BRANCH/<sha10>/wt`, a plan (changed files, native Java changed, changed tests), a watcher process, then the stages. Builds and tests run from `git archive` copies of the worktree (as the laptop script did), so the worktree stays pristine and root-owned container output never lands in it.
- Per job folder `~/cand-builds/<branch>/<sha10>/`: `wt/`, `work/` (build trees, removable with `cand.sh clean`), `jvm/` and `native/` wheels, `jvm.done`, `native.done` (wheel sha256, engine, source commit), `logs/`, `test-logs/<stage>.{log,xml,tsv,json,guards.txt}`, `RESULT.json`, `SUMMARY.txt`, `failing-tests.txt`, `FIRST_ERROR.txt`, `STATE`, `STOPPED`, `tests.pass`. Every wheel is recorded with its sha256; no wheel is ever overwritten (`jvm.done` present = reused, remove it on purpose to redo).
- A failed build prints the first compile error (javac or Maven line, file, line, message, two lines before and the rest after) to stderr and keeps it in `FIRST_ERROR.txt` and RESULT.json; the queue continues with the next branch.
- Provenance (memory `wheel-jars-come-from-image`): the engine jars of the JVM wheel come from the pinned image, so the kit checks that the bridge jar, which is built from the branch's `src/java`, contains the class of every changed Java file, and that the engine jar's buildNumber is the pinned one. Wheels are tested from a throwaway `uv run --reinstall-package` environment (memory `uv-hardlinks-break-jar-swap-ab`: nothing is ever copied into a venv).
- `cand.sh queue FILE` runs the file's lines in order, one job at a time, re-checks the guard and the deadline before every item (a refused item ends the queue and the rest is marked NOT RUN), and prints the table `branch | sha10 | jvm wheel | native wheel | tests passed | tests failed | first failure`; `cand.sh status` prints it for every job directory.

## 4. Static checks, laptop only (run 2026-11-14; the dry run uses a fake docker, no real container, no build)

| check | result |
|---|---|
| `bash -n` of `cand.sh`, `cand_remote.sh`, `docker_ps_filtered.sh` | all ok |
| `compile(src, name, "exec")` and `uv run --with pyflakes python -m pyflakes` of `candlib.py`, `dry_test.py`, `estimate.py` | all ok, no pyflakes output |
| `uv run --no-project --python 3.12 --with packaging python -I dry_test.py` (twice, stable) | 34 passed, 0 failed, no fake process left |
| `lanes.py`, `select_tests.py`, `check_wheel.py` are byte copies of the lane kit's and the laptop candidate's files | sha256 equal when copied |

The dry run proves: the guard refuses beside a fake `bash qZ99.sh` solo stage, a fake `lanes.py run` compare lane, a foreign container, a failing `docker ps` (fails closed) and both kill switch files, and does NOT refuse for `cand-*` containers or a `lanes.py guard` call; a refused `build` exits 4 and creates no job directory; no `CAND_UNTIL` is refused; admission refuses a busy slot and too little memory; a fake branch is fetched, its worktree made, its JVM wheel built with every check (engine buildNumber, bridge classes, wheel name and tag), the changed-file and full JVM stages recorded, native skipped with its reason; a red test is recorded with its name and message; a fake compile error is printed first and clearly; the kill switch file and a solo stage that appears mid-run each stop a running build in about a second (session killed, container removed, STOPPED and RESULT.json written); the queue keeps file order, survives a missing branch and prints the table.

NOT proved here: the real `scripts/build.sh` Docker build, the native image path (copied from the laptop script that passed; only `bash -n` and a read), `systemd-run` scopes, `taskset`, the mini's PATH, network access from the mini to origin and PyPI, and `cand.sh fetch`. `cand.sh check` on the mini covers the tool, image, cgroup and repository parts first.

## 5. How this differs from CI: what a green run here does NOT prove

- It is the branch tip on top of the tag `26.11.1.post3`. GitHub's `pull_request` runs test the MERGE of the branch into the current `main` (which has moved since the tag): a green run here says nothing about conflicts or interactions with main.
- One platform (linux/amd64 on an i9-12900HK, E cores), one Python (3.12 unless widened). CI's pull-request legs are linux/amd64 on four Pythons (JVM), plus the oldest and newest on macOS and Windows, and linux-x86_64 on 3.12 (native); the aarch64, macOS and Windows wheels, the `pyver` job (3.11 to 3.15, free-threaded 3.14t), the examples job, bandit, the dependency audit, the docs build and the lint jobs are not run.
- The engine is the pinned 26.11.1 image, while a JVM pull-request run builds against `arcadedata/arcadedb:latest` (the current snapshot) unless the dispatch pins a tag: compatibility with a newer engine is not tested.
- The version string is `26.11.1.post4.dev0`; `check_version.py`, the plan job and `release_preflight.py` do not run. This is not a release gate.
- Base images are the local ones (`--pull` is removed from the archive copy of `build.sh` unless `CAND_PULL=1`), apt and uv layers are whatever the mini cached, PyPI dependencies are resolved when the uv cache is first filled; CI resolves fresh on each run. The JVM image build is done by the docker daemon and is NOT pinned to the bulk cpuset (assumption: unknown whether BuildKit honours `--cpuset-cpus`; it is a short stage).
- Timing-sensitive or machine-sensitive tests may differ on this CPU and kernel; a red test here needs a look before it is called a bug, a green one is not a CI result. The test stages run on the host from the archive copy, so a port or file the mini's other services use could matter (the tests take free ports themselves).
- Downloads inside builds that the kit cannot avoid: Maven Central (about 470 MB of the engine 26.11.1 modules and plugins; cached in `~/cand-builds/cache/m2` after the first native build, minus `com/arcadedb`), Debian apt and astral.sh (uv) inside `Dockerfile.build`, PyPI (build tools, test dependencies), the AlmaLinux mirror (dnf, only if a package is missing). The first job pays for them.

## 6. Hour estimates (ESTIMATES; the logged inputs are the laptop's post3 candidate run, the factors are assumptions, nothing was measured on the mini)

Pasted by script (`uv run --no-project python -I estimate.py`):

```
INPUT (laptop, post3 candidate, logged): jvm_build 2.3 min; native_build 2.9 min; native_image_only 2.5 min; jvm_changed 0.9 min; jvm_full 10.7 min; native_changed 0.5 min; native_full 8.8 min
ASSUMPTIONS: E 12-17 (bulk lane): tests x3.0, builds x4.0; wide 0-17: tests x1.5, builds x2.0; first-job extras (min) {'jvm': 8, 'native': 12, 'tests': 10}

### cpu set E 12-17 (bulk lane)
| branch | side | builds h | tests h | hours (first job incl. cold extras) | quick loop h (builds + changed tests only) |
|---|---|---|---|---|---|
| jvm-graph-batch-typed | jvm | 0.34 | 0.60 | 1.44 | 0.41 |
| native-graph-batch-frame | native | 0.34 | 0.51 | 0.85 | 0.41 |
| jvm-insert-many-typed | jvm | 0.34 | 0.60 | 0.94 | 0.41 |
| native-count | native | 0.34 | 0.51 | 0.85 | 0.41 |
| native-vindex-bin | native | 0.34 | 0.51 | 0.85 | 0.41 |
| native-async-create-batch | native | 0.34 | 0.51 | 0.85 | 0.41 |
| frame-rid-list-kinds | both | 0.34 | 1.04 | 1.38 | 0.41 |
| residual-jvm-reader-rid | jvm | 0.34 | 0.60 | 0.94 | 0.41 |
| residual-jvm-new-edge | jvm | 0.34 | 0.60 | 0.94 | 0.41 |
| residual-native-reply-tail | native | 0.34 | 0.51 | 0.85 | 0.41 |
| TOTAL queue of 10, one at a time | | | | 9.9 | |

### cpu set wide 0-17
| branch | side | builds h | tests h | hours (first job incl. cold extras) | quick loop h (builds + changed tests only) |
|---|---|---|---|---|---|
| jvm-graph-batch-typed | jvm | 0.17 | 0.30 | 0.97 | 0.21 |
| native-graph-batch-frame | native | 0.17 | 0.25 | 0.42 | 0.21 |
| jvm-insert-many-typed | jvm | 0.17 | 0.30 | 0.47 | 0.21 |
| native-count | native | 0.17 | 0.25 | 0.42 | 0.21 |
| native-vindex-bin | native | 0.17 | 0.25 | 0.42 | 0.21 |
| native-async-create-batch | native | 0.17 | 0.25 | 0.42 | 0.21 |
| frame-rid-list-kinds | both | 0.17 | 0.52 | 0.69 | 0.21 |
| residual-jvm-reader-rid | jvm | 0.17 | 0.30 | 0.47 | 0.21 |
| residual-jvm-new-edge | jvm | 0.17 | 0.30 | 0.47 | 0.21 |
| residual-native-reply-tail | native | 0.17 | 0.25 | 0.42 | 0.21 |
| TOTAL queue of 10, one at a time | | | | 5.2 | |

For comparison, the laptop run of the post3 candidate took 0.43 h end to end (both builds and all four stages); CI builds the native image alone in about 100 minutes of a crowded pool (DECISIONS #334).
```

Reading: the first useful signal (JVM compile and wheel, then the changed tests of the JVM wheel) comes after about 10 to 20 minutes on the bulk lane once the first job has warmed the caches; the whole queue of ten is a night, not a window of an hour. Not counted: `cand.sh fetch` (downloads), reruns, and the time the guard refuses. CI's 100-minute native image build of a crowded pool is the comparison, not the laptop.

## 7. Commands for the parent (after the owner's word; `export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh` first; each one is read-only until `fetch`)

1. `bash cand_remote.sh deploy` : copies the kit (a few KB) to `mini:~/cand-builds/kit`, sha256 checked both sides; starts nothing.
2. `bash cand_remote.sh run check` : tools, images, cgroup scope, disk, memory, repository, guard (informational). `FAIL` lines for the manylinux image, GraalVM and the repository are expected before step 3.
3. In an idle window: `CAND_UNTIL='2026-11-15 06:00' bash cand_remote.sh run fetch` : bare mirror of the repo, manylinux image, GraalVM; refuses while the guard is not clean.
4. `CAND_UNTIL=... bash cand_remote.sh run check --net` : asks origin for every queue branch.
5. One branch first: `CAND_UNTIL=... CAND_SIDE=jvm bash cand_remote.sh run run perf/388-jvm-graph-batch-typed` (long: start it with `run_in_background`, never poll with model turns: `until ssh mini 'test ! -e cand-builds/perf/388-jvm-graph-batch-typed/*/job.pid'; do sleep 120; done`, one waiter with a deadline).
6. The queue: `CAND_UNTIL=... bash cand_remote.sh run queue cand-builds/kit/queue-post4.txt` ; the table is the last output and `cand-builds/queue/<id>/SUMMARY.md`.
7. Status and stops: `bash cand_remote.sh run status`; `bash cand_remote.sh run stop perf/388-native-count` (one job); `bash cand_remote.sh run kill-switch on` (all; `off` to clear); `bash cand_remote.sh collect perf/388-native-count` copies the results here without `work/` and `wt/`.
8. Quick loop for a developer: `... run test BRANCH changed` after a build (changed test files only, about a minute on the laptop); `CAND_NATIVE=never` skips the native image for a JVM-only question.
9. After a branch is done: `cand.sh clean BRANCH` removes `work/` and the worktree (wheels and results stay).

## 8. Owner decisions (none taken; the default is what the kit does if nothing is said)

- D1. Go for the mini, and when: the guard refuses until the solo reruns end (late tonight). Default cpuset is the bulk lane E 12-17 (never P cores); `CAND_CPU_SLOTS="0-17"` (wide, about twice as fast by the assumption) only in a window the owner calls idle.
- D2. Network use on the mini: the bare clone of ArcadeData/arcadedb-python, the manylinux_2_28 image (about 1 GB), GraalVM CE 25.4.4.1.1 (about 0.4 GB, sha256 pinned in the repo), Maven Central, PyPI, Debian apt, astral.sh, plus about 3 GB per branch folder and the docker layer store under `/var/lib/docker`.
- D3. Whether the lane kit's `~/ab-lanes/STOP` also stops this kit (default yes), and whether a copy of `lanes.py` here is the guard (default yes: if the lane kit's guard changes, redeploy; `deploy` warns when the two differ).
- D4. Whether a green mini run counts for the post4 go or no-go on Wednesday 2026-11-19, or only CI does (section 5 lists what it does not prove). Default: it is early evidence, never the gate.
- D5. Python legs: 3.12 only (default) or also 3.11 (installed for uv); 3.13 and 3.14 need a download, which is off.
- D6. Mini slowdown and memory reservations are assumptions: the first job's `STATE`, `stages.log` and peak memory will replace them; keep the default floor of 12 GiB until then.

## Files

`cand.sh`, `candlib.py`, `docker_ps_filtered.sh`, `cand_remote.sh` (laptop side), `queue-post4.txt`, `estimate.py`, `dry_test.py`, and byte copies: `lanes.py` (lane kit, the guard), `select_tests.py` and `check_wheel.py` (post3-candidate-local-20261114).
