# Run plan: vector-lifecycle-5397 fixture in an isolated container (draft, 2026-10-30 06:11 KST)

Status: DRAFT. Not queued, nothing executed, nothing downloaded for execution. Needs the user's approval first. Script: `run_fixture.sh` (same dir, not executable, `bash -n` clean).

## Pins

- Fixture: justinblethrow-cloud/arcadedb @ `d8bb90a91ea7567ff7dadc8205faa19af717e353`, `examples/vector-lifecycle-5397/`. Our own pinned hashes (not taken from his SHA256SUMS): `VectorLifecycleProbe.java` 983680e0c5c0792c958db18a60919a1595d1ea86bbbdc40af248a46df3ded2f3, `portable_run.py` e7945416845be98c663be82c3867425ec9d731c081e6b582c7e1374499dadf9b. `prep` aborts on any mismatch.
- Engine: upstream main `313f23e234468eb109da727d5bd88a446a009201` (the SHA his runner requires, and the one of our `~/build-scratch/jars-313f23e234`). First run needs no edit of his PIN. A later run on a newer main or a tiered branch needs his PIN changed (his README says so); that makes a new runner hash, to be recorded.

## Steps

1. `prep` (host, no fixture code runs): fetch the 5 files through the GitHub API into `~/build-scratch/fixture-5397/fixture/`, check hashes, `git clone --local` of `~/build-scratch/arcadedb-main-33e4747` (has 313f23e) detached at the pin into `arcadedb-src/`, copy our engine jar to `arcadedb-src/engine/target/`, write the classpath file (all non-`arcadedb-*` jars of our lib, as /jars/... container paths). No Maven, no network except the gh fetch.
2. `image` (host, network, run once by hand, not in the queue): two derived images `fixture5397-jdk21` / `-jdk25` = stock eclipse-temurin JDK + apt python3 and git (the stock images have neither; checked). Only distro packages; nothing from the fixture or Maven.
3. `run <jdk> <scale>`: `docker run --network none --read-only`, tmpfs /tmp 1 GB, `--cpuset-cpus 14,15`, `--memory 6g --memory-swap 6g`, `--pids-limit 512`, `--cap-drop ALL`, `no-new-privileges`, non-root (host uid), mounts: fixture :ro, source clone :ro, jars :ro, classpath file :ro, one rw dir `~/build-scratch/fixture-5397/scratch/`. Runs `python3 -I portable_run.py` unmodified, with a fresh timestamped output root per run (his runner refuses an existing one). The whole fixture (python, javac, 5 JVMs, the crash kill) lives inside the container, so his SIGKILL cannot reach a host process and the container is removed on exit.
4. After each run: read `RESULT.json`, the per-stage `REPORT.json`, sum the `Building JVector graph index with N vectors` lines per stage from `native.log` (script it, do not type numbers), check `graphRebuildCount` in `phases.jsonl`. Expected on the same revision (his RESULTS.md): 8192 + 37888 online + 10752 recovery = 56832 entries, thresholds 1638/1740/1843/1945, mean recall@10 1.0, neither reopen rebuilds. A deviation on JDK 25 is a finding.

Order: smoke JDK 21, main JDK 21, smoke JDK 25, main JDK 25. About 35 s per main run plus JVM start; one queue line per JDK, total a few minutes.

## Resource and host notes

- Memory: 2 GiB heap + native; cap 6 GB; NEED_GB 6, JOB_MEM_GB 6. His runner reads `/proc/meminfo` (host view in a container) and aborts below 4 GiB MemAvailable: with the laptop at about 5-10 GB available, run it when the heavy lane is quiet (MEASURE 1 does that).
- Disk: database stays under 4 GiB (his guard), expected well under 1 GiB; scratch under `~/build-scratch` (disk, not /tmp).
- Cores 14,15 match his two-CPU assumption (`-XX:ActiveProcessorCount=2`). Per CORES.md cores 4-15 only via the MEASURE queue, hence MEASURE 1.
- Timings are descriptive only (his seconds include verification and the oracle); do not post them next to our rebuild seconds. Post counts, thresholds, pass/fail, JDK, SHAs; label as his fixture on our engine jars at 313f23e234 (superset classpath, see review.md section 3). Logs contain container paths only.

## Draft MEASURE-QUEUE lines (NOT queued; append to MEASURE-QUEUE.txt only after approval and after `prep` and `image` were run by hand)

Format: name | MEASURE | NEED_GB | JOB_MEM_GB | HEAVY_CPUS | command

```
fixture5397-jdk21 | 1 | 6 | 6 | 14,15 | cd $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/fixture-5397-review && bash run_fixture.sh run 21 smoke && bash run_fixture.sh run 21 main
fixture5397-jdk25 | 1 | 6 | 6 | 14,15 | cd $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/fixture-5397-review && bash run_fixture.sh run 25 smoke && bash run_fixture.sh run 25 main
```

Priority note: ArcadeDB performance first (OPEN-ITEMS priority order); this is a correctness/lifecycle fixture on the #5397 thread, an offered favour, low cost.

## Not covered

No PQ, no `REBUILD INDEX`, no cap at 1M, single run per JDK (no repetition claim), no tiered branch yet. The container does not protect against reading what is mounted: only the mounted ro dirs and the one scratch dir are visible to the fixture.
