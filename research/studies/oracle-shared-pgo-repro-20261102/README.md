# Does a `--shared --pgo-instrument` image write its PGO profile?

REMOVE WHEN: the question below is answered by Oracle or dropped (draft prepared 2026-11-02 for the oracle-graalvm-eval-laptop-20261101 study, which dropped its PGO arms because no `default.iprof` appeared).

A tiny Oracle GraalVM native-image shared library (`Lib.java`: a branchy work loop and a `System.exit` entry point) is built with `--shared --pgo-instrument` and driven by a C caller (`caller.c`) in four ways: return from `main` without teardown (`none`), `graal_detach_all_threads_and_tear_down_isolate` (`teardown`), `System.exit` through a `@CEntryPoint` (`exit`), and teardown with `-XX:ProfilesDumpFile=<abs path>` as an isolate argument (`teardown_dumpfile`). Each runs in its own empty directory under `out/`; `run.sh` reports whether any `*.iprof` appeared. Isolate options go through the generated `graal_isolate.h` params struct: `_reserved_1` (argc) and `_reserved_2` (argv, element 0 is the program name), "Internal usage, do not use" in the header comment; `_reserved_3` is `ignore_unrecognized_args`. This is how the project's Python bindings pass `-Xmx` today, but it is not a documented public field.

## How to run

Through the MEASURE queue, not by hand (the build is a 6 GB container on cores 12-15, the run is untimed and light):

    bash build.sh && bash run.sh

Toolchain: Oracle GraalVM 25.0.4+7.1 (extracted under `~/build-scratch/oracle-graalvm-25`, mounted read-only into `quay.io/pypa/manylinux_2_28_x86_64`), `-J-Xmx4g`, no `-O` flag (25.0.4 refuses `-O3` with `--pgo-instrument`). `build.sh` prints the `PGO:` line of the build log; `run.sh` prints `MODE <m> rc=<n> iprof=<path or none>` per mode, and `out/<mode>/caller.out` holds what the caller did. Oracle GraalVM is used for internal evaluation under the GFTC: the built library stays in `build/` (git-ignored) and is not shared.

## Result (2026-11-02 10:44 KST, from run.out; asked as oracle/graal#14861)

    build log: PGO: sampling+instrument
    MODE none rc=0 iprof=none
    MODE teardown rc=0 iprof=none
    MODE exit rc=0 iprof=none
    MODE teardown_dumpfile rc=22 iprof=none

## Result with the flag (2026-11-11 04:44 KST, from run-flag.out; reported on oracle/graal#14861)

Build with `-H:+UnlockExperimentalVMOptions -H:+ProfilingEnableProfileDumpHooks -H:-UnlockExperimentalVMOptions` (flag from wirthi's reply, 2026-11-09; build-flag.out):

    MODE none rc=0 iprof=none
    MODE teardown rc=0 iprof=none
    MODE exit rc=0 iprof=out/exit/default.iprof   (3,594,226 bytes, JSON, 5,174 types)
    MODE teardown_dumpfile rc=0 iprof=none

Only the `System.exit` mode writes a profile; the teardown path (with or without an explicit `-XX:ProfilesDumpFile`) writes none, which Oracle is investigating. Without the flag, `teardown_dumpfile` exited with 22. Open on Oracle's side: the teardown path. Posted: https://github.com/oracle/graal/issues/14861#issuecomment-6777538916

## Draft question for oracle/graal (superseded: posted with the measured results as oracle/graal#14861, 2026-11-02)

Title: How is an instrumented shared library (`--shared --pgo-instrument`) meant to write its profile?

Body:

I build a shared library with Oracle GraalVM 25.0.4+7.1 (GFTC), `native-image --shared --pgo-instrument` (build log: `PGO: sampling+instrument`), and call it from a C program through the generated header. I expected a `default.iprof` to appear, as the PGO documentation describes for instrumented images, but none is written (searched the working directory, `$HOME` and `/tmp`). What I tried, with a minimal reproducer (`Lib.java`, `caller.c`, `build.sh`, `run.sh`, attached):

- return from `main` without teardown: RESULT TO BE FILLED
- `graal_detach_all_threads_and_tear_down_isolate(thread)`: RESULT TO BE FILLED
- a `@CEntryPoint` that calls `System.exit(0)`: RESULT TO BE FILLED
- `-XX:ProfilesDumpFile=<absolute path>` as an isolate argument (argv through the params struct): RESULT TO BE FILLED (in our larger library, `graal_create_isolate` fails with rc=22)

The documentation lists instrument mode for shared libraries and states no limitation. Question: how is an instrumented shared library meant to write its profile (a teardown call, a runtime option, a signal, a dedicated API)? If there is an option or sequence you would like tested, I am glad to run it on our side and report back.
