#!/usr/bin/env python3
"""REMOVE WHEN: the oracle-graalvm-eval-laptop study is finished. i_cancel_timer.py WORKTREE: patches the glue of the INSTRUMENTED image I only
(README amendment 2026-11-02 'teardown fix'). It adds one C entry point, arcadedb_n_cancel_global_timer, that cancels GlobalConfiguration's
daemon java.util.Timer ('Timer-0', created in the class initializer and never cancelled), so the isolate teardown that writes the PGO
profile can finish. The arms (O P G Q R, and the CE copies A Z C) keep the unpatched glue; I is not an arm. The reflective field read has
constant arguments, which native-image folds at build time. Exit 0 = patched (anchor found exactly once), 1 = anchor count wrong."""
import sys

path = sys.argv[1] + "/native/src/main/java/org/humemai/nativelib/NativeExtras.java"
s = open(path).read()
anchor = ('  @CEntryPoint(name = "arcadedb_n_alloc")\n'
          '  public static CCharPointer alloc(final IsolateThread thread, final long size) {\n'
          '    return UnmanagedMemory.malloc(WordFactory.unsigned(size));\n'
          '  }\n')
if s.count(anchor) != 1 or "arcadedb_n_cancel_global_timer" in s or "arcadedb_n_exit" in s:
    print(f"anchor count {s.count(anchor)}, already patched: {'arcadedb_n_cancel_global_timer' in s}")
    sys.exit(1)
added = ('\n'
         '  /**\n'
         '   * PGO training of the oracle-graalvm-eval study only (instrumented image I): cancels GlobalConfiguration\'s daemon Timer, whose\n'
         '   * thread ignores interrupts and so keeps graal_detach_all_threads_and_tear_down_isolate (which writes the profile) waiting forever.\n'
         '   * Returns 0 when cancelled, 1 when the field could not be read.\n'
         '   */\n'
         '  @CEntryPoint(name = "arcadedb_n_cancel_global_timer")\n'
         '  public static int cancelGlobalTimer(final IsolateThread thread) {\n'
         '    try {\n'
         '      final java.lang.reflect.Field timer = com.arcadedb.GlobalConfiguration.class.getDeclaredField("TIMER");\n'
         '      timer.setAccessible(true);\n'
         '      ((java.util.Timer) timer.get(null)).cancel();\n'
         '      return 0;\n'
         '    } catch (final Throwable t) {\n'
         '      swallowed("cancelGlobalTimer", t);\n'
         '      return 1;\n'
         '    }\n'
         '  }\n'
         '\n'
         '  /**\n'
         '   * PGO training only (image I): ends the process through System.exit, which runs the shutdown hooks. Oracle writes the\n'
         '   * instrumented profile "just before exiting"; the isolate teardown alone wrote none (README amendment 2026-11-02 09:xx).\n'
         '   */\n'
         '  @CEntryPoint(name = "arcadedb_n_exit")\n'
         '  public static void exitProcess(final IsolateThread thread, final int status) {\n'
         '    System.exit(status);\n'
         '  }\n')
open(path, "w").write(s.replace(anchor, anchor + added))
print("patched", path)
