# WAL commit durability per platform (2026-10-30)

Question: does `arcadedb.txWalFlush` 1/2 reach stable storage on macOS and Windows, for the JVM package (HotSpot JDK 25) and the native package (GraalVM native image)?

Pins read: OpenJDK tag `jdk-25-ga` = bdbb6ea0c5d65f34ca52ab6c630cece3134a41bd; ArcadeDB `upstream/main` = e353330c5c802419c58aa6590c0ac45a997caa51; Graal checkout at `$BUILD_SCRATCH/graal-g1/work/src/graal` = 7b7825ae92c83d91bb20d76bc64b68b344449cf3.

## Answers

1. `FileChannel.force(boolean)` on JDK 25
   - Path: `sun/nio/ch/FileChannelImpl.java:620` `nd.force(fd, metaData)`, with `nd = new FileDispatcherImpl()` (line 75), `public void force` at 633.
   - Linux/other Unix: `src/java.base/unix/native/libnio/ch/UnixFileDispatcherImpl.c:139-151`: `metaData == false` -> `fdatasync` (line 146), `true` -> `fsync` (line 148). Line 33 `#define fdatasync fsync` is the fallback for platforms without it.
   - macOS: a separate class overrides it. `src/java.base/macosx/classes/sun/nio/ch/FileDispatcherImpl.java:31-37` (`extends UnixFileDispatcherImpl`, `force()` calls its own `force0`, declared at line 51). Native side `src/java.base/macosx/native/libnio/ch/FileDispatcherImpl.c:45-63`: `fcntl(fd, F_FULLFSYNC)` (line 51); only if that fails and the file system is not local (`MNT_LOCAL` clear) does it fall back to `fsync` (line 58). The `md` argument is ignored: on macOS level 1 and level 2 are the same call. The premise "macOS FileChannel.force is plain fsync" is false for JDK 25.
   - Windows: `src/java.base/windows/native/libnio/ch/FileDispatcherImpl.c:340-361`: `FlushFileBuffers(h)` (line 347), `md` ignored; `ERROR_ACCESS_DENIED` is swallowed (read-only handles), other errors throw.
2. GraalVM native image (Substrate VM)
   - No substitution of `FileChannelImpl` or `FileDispatcherImpl` found in `substratevm/src` (grep). `JNIRegistrationJavaNio.java:69` and `:77` only mark `sun.nio.ch.FileChannelImpl` and `sun.nio.ch.FileDispatcherImpl` as run-time initialised; the JDK's `libnio` is linked in as a static JNI library (`JNIRegistrationSupport.java:202` `addStaticJniLibrary`). So the same JDK native code runs: `F_FULLFSYNC` on macOS, `FlushFileBuffers` on Windows, `fdatasync`/`fsync` on Linux. The `fsync` in `PosixUtils.java:195,200` is SVM's own helper for other uses, not on this path.
   - Not verified on a macOS native binary: the macOS static `libnio` comes from the JDK the image is built with, which carries the same sources. The CI arm below is the empirical check.
3. ArcadeDB commit, per level (`upstream/main` e353330c5c)
   - `GlobalConfiguration.java:233-235` `TX_WAL_FLUSH`, default 0. `WALFile.java:839-850` `getWALFlushType`: 0 `NO`, 1 `YES_NOMETADATA`, 2 `YES_FULL`.
   - `WALFile.java:795-801` (`writeTransaction`): `YES_NOMETADATA` -> `force(false)`, `YES_FULL` -> `force(true)`, `NO` -> no call. `WALFile.java:279-288` `force` -> `channel.force(metaData)` (281).
   - With group commit (`TX_WAL_GROUP_COMMIT`, default true, `GlobalConfiguration.java:237-251`) the flush is deferred to `syncIfUnsynced` (`WALFile.java:307-325`, `force(metaData)` at 319), same call, shared by concurrent commits.
   - Data files: `PaginatedComponentFile.java:341-353` `channel.force(withMetaData)`, same JDK path.
   - Effective level is read per commit from `TransactionContext.getWALFlush()` (`TransactionContext.java:1237-1242`: thread override, then `Database.setWALFlush`, then the config read at construction, line 446).
   - Resulting syscalls: Linux 1 = fdatasync, 2 = fsync; macOS 1 = 2 = F_FULLFSYNC; Windows 1 = 2 = FlushFileBuffers.
4. Conclusion
   - JVM package (HotSpot JDK 25) and native package (GraalVM image): txWalFlush=1 or 2 asks the OS for a full device flush on Linux, macOS (F_FULLFSYNC) and Windows (FlushFileBuffers), so power-loss durability is as good as the hardware's flush support. No knob is needed or offered: ArcadeDB makes no F_FULLFSYNC call of its own, the JDK does it. Level 1 vs 2 differs only on Linux.
   - Caveats: (a) the default is 0, which gives no power-loss durability anywhere (process-crash only); (b) the GitHub macOS runners are virtual machines, so a cheap level 2 there can come from the virtualised disk and does not prove plain fsync; (c) a newly created WAL file's directory entry is not fsynced (not investigated here).
   - Upstream (ArcadeDB) issue: not warranted on this evidence. Revisit only if the CI arm shows macOS level 2 near level 0 on both backends, and then as a question about the runner's disk first.

## CI arm

Branch `bench/xplat-vector-smoke` of ArcadeData/arcadedb-python, commit bf89c26fdb79eb61d1a00656e0b79039548fb4ff: new `scripts/xplat_commit_cost.py` plus one step "Commit cost per WAL flush level" in `smoke` of `.github/workflows/xplat-vector-smoke.yml` (job count unchanged). 500 single-row transactions per level, fresh database per level, level set with SQL ``ALTER DATABASE `arcadedb.txWalFlush` n`` and `db.set_wal_flush` and read back via `SELECT FROM schema:database`. Prints `COMMIT <platform> backend=<b> walflush=<n> p50_ms=<x> ...` per backend and platform (also in the job summary).

Run id (push trigger): 40927995213. Not waited for.

Local check (Linux, native wheel e353330c5c, disk-backed TMPDIR, n=200): walflush=0 p50 0.07 ms, 1 p50 5.11 ms, 2 p50 5.37 ms. The JVM backend was not run locally (no JVM wheel at hand); its readback uses `db._java_db.getWALFlushSetting()` and is diagnostics only. Compile and pyflakes pass; pre-commit (black, isort, actionlint hook) passes.
