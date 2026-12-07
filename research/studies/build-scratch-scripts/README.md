<!-- REMOVE WHEN: the ArcadeDB benchmark campaign ends (WORKLIST December cleanup); until then it is the index of where the scripts that used to live in ~/build-scratch are now. -->

# Scripts moved out of ~/build-scratch (2026-10-30)

JVM flags: not a study, an index of relocated scripts (nothing here is run as a measurement), so no `-XX:+UseCompactObjectHeaders` rule applies; default object headers wherever an archived script ran.

Scripts live in the repos; ~/build-scratch keeps outputs only (CHECKS.md, "Where things live"). Each folder below holds the scripts of the build-scratch folder of the same name, with the same relative layout. Outputs, logs, jars, wheels and databases stayed in `$BUILD_SCRATCH/<folder>/`; the moved scripts name those outputs by absolute path. Run a script with the build-scratch folder as the working directory when it writes relative paths (`cd $BUILD_SCRATCH/<folder> && bash <new path>`).

Exceptions: `graal-master-e9274fd5f8` is now `../graalmaster-vectorapi-ab-20261030/`, `native-e353330c5c` is `../native-opt-ab-laptop-20261025/build/native-e353330c5c/`, `native-opt-e353330c5c` is `../native-opt-ab-laptop-20261025/build/`, and the loose scripts of the build-scratch top level are in `tools/`.

Retired scripts (no reference, job finished) are in `archive/build-scratch-scripts-20261030.tar.zst`, listed with purpose in `archive/build-scratch-scripts-20261030.txt`; paths inside the tarball are relative to `$BUILD_SCRATCH`.

Weekly guard: `tools/hygiene.py` lists queue lines or units that run a script under ~/build-scratch and any new script there (CHECKS.md row 41).

| old build-scratch folder | scripts | now in |
|---|---|---|
| `ajl-out` | 4 | `repros/build-scratch-scripts/ajl-out/` |
| `alloc-10582` | 4 | `repros/build-scratch-scripts/alloc-10582/` |
| `ap-jep498-work` | 4 | `repros/build-scratch-scripts/ap-jep498-work/` |
| `(top level)` | 21 | `repros/build-scratch-scripts/tools/` |
| `cap-rule-188` | 2 | `repros/build-scratch-scripts/cap-rule-188/` |
| `crate-smoke` | 2 | `repros/build-scratch-scripts/crate-smoke/` |
| `drv109` | 4 | `repros/build-scratch-scripts/drv109/` |
| `engine-alloc-prs` | 1 | `repros/build-scratch-scripts/engine-alloc-prs/` |
| `fresh-10261` | 3 | `repros/build-scratch-scripts/fresh-10261/` |
| `graal-master-e9274fd5f8` | 9 | `repros/graalmaster-vectorapi-ab-20261030/` |
| `integ` | 6 | `repros/build-scratch-scripts/integ/` |
| `jlink-trim-logs` | 3 | `repros/build-scratch-scripts/jlink-trim-logs/` |
| `jpype-signals` | 47 | `repros/build-scratch-scripts/jpype-signals/` |
| `ladybug-repin-run` | 3 | `repros/build-scratch-scripts/ladybug-repin-run/` |
| `lane-334-out` | 1 | `repros/build-scratch-scripts/lane-334-out/` |
| `native-e353330c5c` | 7 | `repros/native-opt-ab-laptop-20261025/build/native-e353330c5c/` |
| `native-lib` | 16 | `repros/build-scratch-scripts/native-lib/` |
| `native-opt-e353330c5c` | 1 | `repros/native-opt-ab-laptop-20261025/build/` |
| `night-guard` | 1 | `repros/build-scratch-scripts/night-guard/` |
| `openj9` | 2 | `repros/build-scratch-scripts/openj9/` |
| `pq-speed-prep-src` | 20 | `repros/build-scratch-scripts/pq-speed-prep-src/` |
| `pq10571-run` | 3 | `repros/build-scratch-scripts/pq10571-run/` |
| `pr-alloc` | 4 | `repros/build-scratch-scripts/pr-alloc/` |
| `redis-docs` | 10 | `repros/build-scratch-scripts/redis-docs/` |
| `relaunch-20261024` | 3 | `repros/build-scratch-scripts/relaunch-20261024/` |
| `sdd-smoke` | 4 | `repros/build-scratch-scripts/sdd-smoke/` |
| `sigint-diag` | 9 | `repros/build-scratch-scripts/sigint-diag/` |
| `sigint-work` | 9 | `repros/build-scratch-scripts/sigint-work/` |
| `smoke-554` | 2 | `repros/build-scratch-scripts/smoke-554/` |
| `waiters` | 2 | `repros/build-scratch-scripts/waiters/` |
| `xmn-check` | 2 | `repros/build-scratch-scripts/xmn-check/` |

Added 2026-11-02 (weekly hygiene report): `fixture-5397/fixture/` (portable_run.py, VectorLifecycleProbe.java, README, RESULTS, SHA256SUMS) and `mini-audit-20261030/tools/audit.py`; `graal-master-e9274fd5f8/patched/build-image.sh` went to `../graalmaster-vectorapi-ab-20261030/patched/`. The other new scripts the report lists (iswc-figs, jamango-recordings, relay-robot-spike) belong to the user's other areas and are left to those sessions.
