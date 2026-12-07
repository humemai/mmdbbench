<!-- REMOVE WHEN: the finding is filed upstream with these results, or dropped. Prepared 2026-11-02 05:3x KST, nothing run yet. -->
# global-timer-teardown: GlobalConfiguration's eager daemon Timer and the native isolate teardown

JVM flags: no `-XX:+UseCompactObjectHeaders` and default object headers on purpose; correctness check: the verdict does not depend on JVM flags.

**Why.** The Oracle PGO training hung in `graal_detach_all_threads_and_tear_down_isolate` (oracle-graalvm-eval README amendment 2026-11-02): the only Java thread left was `Timer-0`, which is `GlobalConfiguration.TIMER = new Timer(true)`, created in the class initializer. Only `arcadedb.dumpMetricsEvery` (default 0, off) schedules on it, and nothing cancels it; `TimerThread` swallows interrupts. If that holds on the JVM and on the shipped GraalVM CE library too, an application that embeds the native library cannot tear down its isolate (to unload the library, or to end cleanly), which is an engine finding for upstream (Java repro, per memory upstream-repros-in-java).

**Checks (`run.sh`, one MEASURE-QUEUE line, MEASURE 0, about 3 minutes):**
1. `GlobalTimerRepro.java` on JDK 25 and 21, engine jars of main f9d9942762: a `Timer-N` thread appears after reading one setting with `dumpMetricsEvery=0`, survives a database create/close and an interrupt (`RESULT timer_started_without_use=true timer_survives=true` expected).
2. `ce_teardown.py` with the GraalVM CE 25.4.4.1.1 library (`img/A` of the Oracle study): create, write, close, then the teardown, under `timeout 120` (exit 124 = hang).

**Decision rule.** File upstream only if (1) shows the timer started without use and surviving on both JDKs AND (2) hangs on CE. If (2) returns, the CE teardown does not wait on daemon threads and the hang is specific to the Oracle instrumented image: then a note on the Oracle study only, no upstream issue. The issue proposes a lazily created timer (only when `dumpMetricsEvery > 0`) or a cancellable shared scheduler, and offers the PR with a test.

## Result 2026-11-02 08:25 KST (run 08:21 to 08:24, ~/build-scratch/global-timer-teardown-20261102/)

1. JDK 25.0.5 and 21.0.12: `RESULT timer_started_without_use=true timer_survives=true` on both (Timer-0, daemon, WAITING after reading one setting with dumpMetricsEvery=0; alive after a database create/close and an interrupt).
2. CE 25.4.4.1.1 library (img/A): the teardown hung, `ce rc=124` after 120 s.

Both conditions of the decision rule hold: filed as ArcadeData/arcadedb#11119 with an offer of the lazy-holder PR (OPEN-ITEMS 110).
