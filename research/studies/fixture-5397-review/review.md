# Review of justinblethrow-cloud vector-lifecycle-5397 fixture (read-only)

Reviewed 2026-10-30 06:10 KST. Source: github.com/justinblethrow-cloud/arcadedb, SHA d8bb90a91ea7567ff7dadc8205faa19af717e353, examples/vector-lifecycle-5397/. Read through the GitHub contents API only; plain-text copies for reading are in `src/*.txt` (never executed, never compiled, no exec bit). The sha256 of the fetched `VectorLifecycleProbe.java` (983680e0...) and `portable_run.py` (e7945416...) match his `SHA256SUMS`.

Files: LICENSE (Apache 2.0), README.md, RESULTS.md, SHA256SUMS, VectorLifecycleProbe.java (22 KB, the workload), portable_run.py (7.8 KB, the runner). Nothing else: no build file, no shell scripts, no binaries, no submodules.

## 1. What it does

Entry point: `python3 portable_run.py --source <arcadedb git checkout at PIN> --dependencies <classpath file> --output <new dir> --scale smoke|main [--java <java>]`.

Runner (Python, stdlib only):
- Requires `--source` to be a git checkout whose HEAD is exactly `313f23e234468eb109da727d5bd88a446a009201` (our engine pin of 2026-10-29, same SHA as our `jars-313f23e234`) with no tracked changes; reads `engine/target/arcadedb-engine-26.11.1-SNAPSHOT.jar` from it.
- Compiles `VectorLifecycleProbe.java` with `java -m jdk.compiler/com.sun.tools.javac.Main -proc:none` into `<output>/classes` (so the JDK, not a JRE, is needed).
- Runs five JVM lifetimes in order: seed, reopen_clean, crash_writer, recover, reopen_after_recovery. Each is `java -Xms256m -Xmx2g -XX:ActiveProcessorCount=2 --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp ...`.
- Crash stage: waits for `CRASH_READY.json`, validates the marker (pid, nonce, db path, counts, WAL mode, manifest hash), then `child.kill()` on its own Popen child (SIGKILL), and asserts exit -9.
- Guards every second: >= 4 GiB free disk, database dir <= 4 GiB, >= 4 GiB MemAvailable (reads /proc/meminfo, which inside a container shows HOST memory). Per-stage deadline 900 s, overall 1800 s.

Probe (Java, ArcadeDB engine API embedded, no server):
- Builds a 768-d, 64-cluster synthetic corpus, `LSM_VECTOR` (COSINE, NONE, maxConnections 16, beamWidth 100, single bucket) built once by `CREATE INDEX`, then churn rounds (update/delete/insert), then verifies every record exactly against an in-memory model and 24 queries against an exhaustive double-precision oracle.
- Sets engine config in-process: WAL on, `TX_WAL_FLUSH=2` (YES_FULL), group commit off, `VECTOR_INDEX_GRAPH_BUILD_PARALLELISM=2`, `VECTOR_INDEX_INACTIVITY_REBUILD_TIMEOUT_MS=0` (inactivity trigger off), `MAX_PAGE_RAM=64` (MB), `ASYNC_WORKER_THREADS=2`.

## 2. Risk review (the user's decision input)

| Item | Finding |
|---|---|
| Network | None. No sockets, URL, HttpClient, no server start in either file. Only network use is in the README build recipe (git clone + Maven wrapper), which we do not follow. |
| Downloads / remote code | None. No reflection (`Class.forName`, `ClassLoader`, `MethodHandle`) and no dynamic loading. Compilation is of his own local .java file. |
| Process spawning | Python: fixed argument lists, no `shell=True`: `git -C src rev-parse HEAD`, `git -C src status --porcelain`, `java -version`, javac via `java -m`, and the 5 probe JVMs. Java: no `Runtime.exec`/`ProcessBuilder`; only `ProcessHandle` reads of its parent. |
| Kill | Only `child.kill()` on the Popen it created (plus a `finally` kill of the same child). No name lookup, no pkill, no process group. In-JVM watchdog thread calls `Runtime.halt(72/73)` on its own JVM if the parent dies or a 930 s deadline passes. |
| Deletions | None in either file: no `rm`, `shutil.rmtree`, `Files.delete`. Files are created with mode `x`/CREATE_NEW; the runner refuses a pre-existing output dir. (The probe deletes records in its own disposable database, which is the workload.) |
| Paths outside work dir | Writes only under `--output` (stage dirs, `database/`, `classes/`, JSON receipts, `IDENTITIES_*.json` in the output root via `output.getParent()`). Reads: `--source` (git, engine jar), `--dependencies` file and the jars it lists, /proc/meminfo, the helper next to the runner. Nothing under $HOME, /tmp or system paths by its own code. The JVM itself uses java.io.tmpdir. |
| Resource | Up to 4 GiB disk, 2 GiB heap, 2 CPUs by flag; whole main run 35 s on his host. |
| Secrets / env | Reads no environment variables, no credentials. Logs record absolute local paths (his README warns). |
| Integrity | The two code files match his SHA256SUMS. Weak point: SHA256SUMS lives in the same tree, so we also pin the two hashes in our own script (run-plan.md). |
| Supply chain beyond the two files | The engine jars come from our own build of upstream 313f23e234 (not his). He can change nothing after we pin the SHA. |

Verdict on risk: low. Nothing found that touches the network, loads remote code, deletes files or leaves its work dir. Residual risk is only generic (it is arbitrary code running with our JVM), which the container (no network, read-only source, non-root, cap-drop, cpuset, memory cap) covers.

## 3. Dependencies and build needs

- Build tool: none for the fixture itself (single .java file compiled by the runner; single-file python). Python 3.11+ (uses `hashlib.file_digest`), git, a JDK with `jdk.compiler`.
- Engine: README says clone ArcadeData/arcadedb at 313f23e234, `./mvnw -pl engine -am package -Dmaven.test.skip=true` and `mvnw dependency:build-classpath`. That needs Maven Central. We skip it: our `~/build-scratch/jars-313f23e234/arcadedb-lib` is the same commit (BUILD-INFO.txt: commit 313f23e234468eb109da727d5bd88a446a009201, 85 jars, JVector 4.0.2) and contains `arcadedb-engine-26.11.1-SNAPSHOT.jar` plus all runtime jars.
- The runner insists on a git checkout at PIN to read `engine/target/*.jar`: use a local clone from `~/build-scratch/arcadedb-main-33e4747` (contains the commit; verified with `git cat-file -t`), copy our engine jar to `engine/target/`.
- Classpath deviation: his file lists the engine's runtime classpath (37 entries: 35 jars + 2 POMs). Ours would be all 69 non-`arcadedb-*` jars of the distribution lib, a superset (adds e.g. lucene, graal, polyglot). Same class versions; class loading of unused jars does not change the vector path. PLAN.json hashes will therefore differ from his. If exactness matters, derive the engine's exact runtime list from the clone's `engine/pom.xml` after approval.
- The stock `eclipse-temurin:21-jdk` / `:25-jdk` images (present locally) have no python3 and no git (checked: `python3: not found`). A derived image (apt install python3 git, network only at image build, distro packages only) is needed.

## 4. How it measures, and comparability with our #5397 harness (OPEN-ITEMS #81)

Measures (all in `phases.jsonl`, `native.log`, `REPORT.json`):
- Construction counts: sum of N in the engine log line `Building JVector graph index with N vectors`, split by attempt with/without `JVector graph index built successfully` (README, RESULTS: 8192 initial, +37888 online, +10752 recovery = 56832).
- `getStats()` snapshots at every phase: `graphRebuildCount`, `mutationsSinceRebuild`, `effectiveMutationsThreshold`, `asyncRebuildInProgress`, `graphNodeCount`, `lastBuildSkippedRecords`.
- Correctness: every record's id/version/vector bits/RID against a model; recall@10 on 24 queries vs exhaustive oracle (efSearch 256, k 10), self-retrieval probes, deleted-vector probes, 120 s settle of background rebuild.
- Timing: per-phase wall seconds, but they include record verification and the in-JVM oracle, so they are NOT rebuild durations.

Comparable with ours:
- Same source semantics. His thresholds 1638, 1740, 1843, 1945 equal 0.2 x live graph (8192 .. 9728), i.e. the `max(100, min(0.2 x graph, 50000))` rule we read in the source on 2026-10-28; his "every round rebuilds the entire live corpus" equals our rscale result (every churn rebuild FULL, N of N). His 56832 total construction entries is a count we can compare as an exact deterministic number, and the count is host-independent.
- `graphRebuildCount` and construction N per rebuild are the right cross-check on main vs a tiered branch.

Not comparable:
- Scale and shape: 8192-10752 x 768-d synthetic clusters vs our SIFT 100k/1M x 128-d (and 1536-d for PQ). No amortisation, the 50000 cap is never reached.
- Recall: 1.0 everywhere on 64 well separated clusters; it is a correctness check, not our recall@10 (0.93-0.997 on SIFT). Do not put it next to ours.
- Threads/CPU: 2 build threads and 2 CPUs vs our 1 and 6.
- Timings: his seconds include verification; ours are rebuild-only seconds. Only counts compare.
- Differences in config: inactivity timer off, `MAX_PAGE_RAM=64`, `YES_FULL` WAL, update counted as remove+insert (2560 pending per round). Ours default these.
- Coverage gaps (his own list): no PQ, no `REBUILD INDEX`, no 1M cap, single host, one JDK so far (JDK 25 is the ask for us).

Value for #5397: a deterministic regression/lifecycle guard (crash recovery, RID stability, deleted/updated vectors not returned) that we can run on main now and on a tiered branch later; not a performance benchmark.

## 5. Recommendation

Approve the isolated run (smoke then main, JDK 21 and 25, in the container of run-plan.md). Risk found: none beyond generic arbitrary-code execution, which the container confines. Expected cost: about 2 minutes per JDK, 6 GB RAM, cores 14,15. Results to post on #5397 should report only counts, thresholds, pass/fail and JDK, labelled as his fixture on our engine jars at 313f23e234; no seconds comparison with our harness.
