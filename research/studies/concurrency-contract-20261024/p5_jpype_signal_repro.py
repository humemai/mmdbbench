"""Minimal repro, JPype only (no ArcadeDB): after jpype.startJVM(interrupt=False) a SIGINT does not wake a main thread that sleeps in Python, and SIGTERM aborts the process (-6).

    uv run --frozen python p5_jpype_signal_repro.py <path to libjvm.so>      (run in envs/jvm; any JVM works)

For each case a child starts the JVM (or not), prints READY, then sleeps 30 s in time.sleep(); the parent sends the signal after 1 s and
waits 8 s. Expected for a process without a JVM (case nojvm): SIGINT -> KeyboardInterrupt at once (exit 0 here, the child catches it), SIGTERM -> -15.
"""
import os, signal, subprocess, sys, time

CASES = ["nojvm", "jvm_default", "jvm_restored"]


def child(case, libjvm):
    if case != "nojvm":
        import jpype
        jpype.startJVM(libjvm, interrupt=False)          # what arcadedb_embedded.start_jvm() does by default
        if case == "jvm_restored":                        # the fix of humemai/arcadedb-embedded-python#494
            for s in (signal.SIGINT, signal.SIGTERM):
                signal.signal(s, signal.getsignal(s))
    print("READY", flush=True)
    t0 = time.time()
    try:
        time.sleep(30)
        print(f"SLEPT_FULL {time.time() - t0:.1f}s", flush=True)
    except KeyboardInterrupt:
        print(f"KEYBOARD_INTERRUPT after {time.time() - t0:.1f}s", flush=True)


def main():
    libjvm = sys.argv[1]
    for case in CASES:
        for sig in (signal.SIGINT, signal.SIGTERM):
            p = subprocess.Popen([sys.executable, "-u", __file__, "--child", case, libjvm], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            assert p.stdout.readline().startswith("READY")
            time.sleep(1); os.kill(p.pid, sig)
            try:
                p.wait(timeout=8); how = "exited"
            except subprocess.TimeoutExpired:
                how = "HUNG (still sleeping 8 s after the signal)"; p.kill(); p.wait()
            out = p.stdout.read().strip().replace("\n", " ")
            print(f"{case:13s} {signal.Signals(sig).name:8s} {how:42s} rc={p.returncode} {out}", flush=True)


if __name__ == "__main__":
    child(sys.argv[2], sys.argv[3]) if len(sys.argv) > 1 and sys.argv[1] == "--child" else main()
