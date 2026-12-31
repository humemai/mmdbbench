"""Settings and process checks shared by the ArcadeDB correctness pilots."""

from contextlib import contextmanager
import signal
import tempfile
import threading

import arcadedb_build


def restore_hup(owner):
    # The JVM wheel restores Python's SIGINT and SIGTERM handlers but leaves SIGHUP with HotSpot.
    if owner.ARCADEDB_BUILD == "jvm" and threading.current_thread() is threading.main_thread():
        handler = signal.getsignal(signal.SIGHUP)
        if callable(handler):
            signal.signal(signal.SIGHUP, handler)


def arcade_settings(owner):
    observed = owner.settings()
    if owner.ARCADEDB_BUILD == "native":
        args = (owner.ai.effective_native_args() or "").split()
    else:
        import jpype

        factory = jpype.JClass("java.lang.management.ManagementFactory")
        args = list(map(str, factory.getRuntimeMXBean().getInputArguments()))
    heap = [
        a
        for a in args
        if a.startswith(("-Xmx", "-Xms", "-XX:MaxHeapSize=", "-XX:InitialHeapSize=", "-XX:MinHeapSize="))
    ]
    if observed["txWalFlush"] != 0 or heap != [f"-Xmx{observed['heap']}"]:
        raise ValueError(f"unexpected ArcadeDB settings: {observed}, heap arguments {heap}")
    return dict(observed, heap_args=heap, version=observed["arcadedb_package"])


def verify_arcade_server(engine, db_dir, argv):
    settings = engine.settings()
    # With one CPU HotSpot can report a smaller usable heap. Verify the actual launch option as well.
    heap = [
        a
        for a in argv
        if a.startswith(("-Xmx", "-Xms", "-XX:MaxHeapSize=", "-XX:InitialHeapSize=", "-XX:MinHeapSize="))
    ]
    usable = settings["heap_max_bytes_read_back"]
    if (
        settings["txWalFlush"] != 0
        or heap != ["-Xmx1g"]
        or not usable
        or not 0 < usable <= 2**30
        or (engine.ARCADEDB_BUILD == "native" and usable != 2**30)
    ):
        raise ValueError(f"unexpected ArcadeDB server settings: {settings}, heap arguments {heap}")
    if not db_dir.is_dir() or db_dir.is_symlink():
        raise ValueError("ArcadeDB did not use the private store")
    return dict(settings, version=engine.version(), retry_reused=False, heap_args=heap)


@contextmanager
def arcade_process(cell, root, cmd, env):
    errors = []
    try:
        # SIGTERM can produce a conventional exit code or signal termination after shutdown hooks.
        with (
            tempfile.TemporaryFile() as log,
            cell.process(root, cmd, errors, log=log, extra_env=env, stop_codes=(0, 143, -15)) as child,
        ):
            yield child
    except BaseException as exc:
        for error in errors:
            exc.add_note(error)
        raise
    if errors:
        raise RuntimeError("; ".join(errors))


def server_command(owner, root):
    home = "/home/arcadedb"
    db_root = root / "databases"
    db_root.mkdir(exist_ok=True)
    flags = arcadedb_build.with_limits(owner.java_opts()) + f" -Darcadedb.server.databaseDirectory={db_root}"
    if owner.ARCADEDB_BUILD == "jvm":
        cmd = [home + "/bin/server.sh"]
        env = dict(JAVA_OPTS=flags, ARCADEDB_OPTS_GC="", ARCADEDB_PID=str(root / "db.pid"))
    else:
        cmd = [
            home + "/bin/arcadedb",
            "-Duser.home=" + home,
            "-Dorg.jline.terminal.dumb=true",
            "-Djava.util.logging.config.file=" + home + "/config/arcadedb-log.properties",
            *flags.split(),
        ]
        env = {}
    return cmd, env
