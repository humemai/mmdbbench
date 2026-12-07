# Engine proofs for the pin-vs-main refresh (2026-10-04, laptop)

Each line below was printed by the engine itself, inside the image the timed cells ran, by `engine_proof.py` (`com.arcadedb.Constants`, plus the code source of `com.arcadedb.database.LocalDatabase`). Raw output: `proof_pin.txt`, `proof_new.txt`.

| | pin arm | new arm |
|---|---|---|
| image | `refresh-arcadedb:pin` = `sha256:92d2dc7857e6dbc62104c1b287cd6e60d07b3044bb7fcecfa8fa177a5d035515` | `refresh-arcadedb:new` = `sha256:5668748ac3206ba3d911e7358b86dc096b313ed0c471e6c0d08d0f85917a829a` |
| base | `refresh-arcadedb:base` = `dbbench:arcadedb` as built 2026-09-18 (`sha256:e6c85a25a9b8...`), same numpy 2.5.3 / pandas 3.0.6 / pyarrow 25.0.1 / jpype1 1.7.1 | same |
| wheel | `wheels/pin/arcadedb_embedded-26.10.1.dev0-cp312-...whl` sha256 `f5a16d30...` | `wheels/new/...whl` sha256 `f65add0e...` |
| engine `getVersion()` | `26.10.1-SNAPSHOT (build 417314c18da782620463bc7c09ac6bd34ac6fbda/1789635068277/main)` | `26.10.1-SNAPSHOT (build aad6c99673df78b55f715888737088c515d5ce7f/1791089167067/UNKNOWN)` |
| engine `getBuildNumber()` | `417314c18da782620463bc7c09ac6bd34ac6fbda` | `aad6c99673df78b55f715888737088c515d5ce7f` |
| LocalDatabase loaded from | `.../arcadedb_embedded/jars/arcadedb-engine-26.10.1-SNAPSHOT.jar`, sha256 `19094f6a...` | same path, sha256 `52b75b61...` |
| JVM | 25.0.4.1+10-LTS (the wheel's jlink JRE; `jre/release` byte-identical between the wheels) | same |
| jars in wheel | 64; shaded: bolt, postgresw, redisw (none carries `com/arcadedb/database/*`); `arcadedb-ha-raft-*-shaded.jar` excluded by `jar_exclusions.txt` | same |

## What each build number means

- **pin**: `417314c18` is the campaign pin. The engine jar (sha256 `19094f6a...`) is byte-identical to the one in the wheel inside `dbbench:arcadedb` (the image every published embedded row ran in) and to `/home/arcadedb/lib/arcadedb-engine-26.10.1-SNAPSHOT.jar` in `arcadedata/arcadedb@sha256:ccb0ad1f6e52...` (the pinned upstream image). The jar dir `~/build-scratch/refresh/jars-pin-417314c18` was copied out of that image (86 jars).
- **new**: the engine jar was compiled in `~/build-scratch/wt-98a1fd8134` (a worktree whose HEAD is `98a1fd8134`, upstream merge of PR #9153 at 2026-10-04 00:44 -0400). The build plugin stamps builds of that worktree `aad6c99673` (the merged PR head, second parent of `98a1fd8134`): a second build of the same worktree a minute later carries the same stamp. The jar was built from the MERGE tree, not from `aad6c99673`: its `GlobalConfiguration.class` contains the string "brackets, braces (map/JSON literals) and CASE", which is in `98a1fd8134:engine/src/main/java/com/arcadedb/GlobalConfiguration.java` and not in `aad6c99673`'s (`grep -c`: 1 and 0). So "new" = upstream main at merge `98a1fd8134`; the engine prints `aad6c99673` for it. 1,952 commits separate `417314c18` and `aad6c99673`.

## Caveats on the new jar dir (`~/build-scratch/jars-98a1fd8134`)

`build-sync-jars.sh` copies a base dir (`jars-cecb369df9`) and overwrites only engine, server, and studio from the worktree; its Maven run (`build-98a1fd8134-sync.log`) FAILED at `arcadedb-studio` (npm EACCES) after the engine module was built. Consequences: the engine jar is fresh (above); the studio and possibly server jars are not from `98a1fd8134`; `network`, `integration`, `graphql`, `console`, `mcp` come from the older base; `arcadedb-ha-raft-*-shaded.jar` carries an engine copy stamped `fe9ed7871d` (2026-10-02). None of these affects the embedded arms measured here: the engine classes load only from the engine jar (printed above), and the HA shaded jar is excluded from the wheel. A served-arm A/B could NOT use this dir as is.

## Both wheels come from the same bindings source

Built by `bindings/python/scripts/build.sh linux/amd64 3.12 <jar dir>` from one `git archive` of HEAD `5a6db49afe` (`~/build-scratch/refresh/src`), so only the jars differ: the Python files in the two wheels are byte-identical (`diff -r`), the bridge jar is compiled from the same source against each jar set. Jar-set differences besides the ArcadeDB modules: jvector 4.0.0-rc.9 -> 4.0.1, graal-sdk/polyglot/collections/nativeimage/word/xz/jniutils 25.3.4.1 -> 25.0.2, lz4-java 1.11.2 -> 1.11.3, slf4j 2.0.19 -> 2.0.20. This isolates the ENGINE (and its bundled libraries); the pin arm is therefore not the exact wheel the campaign ran (that wheel had September bindings code), it is the campaign's engine under today's bindings.

Build hygiene: both builds ran through a `docker` shim (`~/build-scratch/refresh/shim/docker`) that adds `--cpuset-cpus 12-15 --memory 6g` to `docker build` (legacy builder, which honours it) and drops `--pull`, so the moving `arcadedata/arcadedb:26.10.1-SNAPSHOT` tag was never re-pulled (with `USE_LOCAL_JARS=1` its jars are unused). Wheels were written to the scratch export's `dist/` and moved to `~/build-scratch/refresh/wheels/{pin,new}`; `bindings/python/dist` in the repo was not touched.
