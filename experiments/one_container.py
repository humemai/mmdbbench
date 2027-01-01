"""One container for one test: the driver and every server process under one CPU quota and one memory ceiling (humemai/mmdbbench#1112).

The container is the database's own pinned image (ArcadeDB's, ArangoDB's and TimescaleDB's have a glibc runtime added, `glibc_image`); the uv-managed Python, its environment, the harness folder and the work and data
folders are bind mounted at the paths they have on the host, so the command that runs inside is the command that ran outside. The server is a child of the driver.
The pilots (`shared_pilot.py`) take their flags and mounts from here too.

The container shares the host's PID and cgroup namespaces: a process has one PID inside and outside (the foreign-load covariates and the driver's process walks keep
working), and `cell_budget.check_driver` reads the container's own scope as it reads an embedded test's."""

import ctypes
import importlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import subprocess
import sys
import time

import glibc_image
import hostjob
import memory_peak

HERE = os.path.dirname(os.path.abspath(__file__))
# The one file outside `experiments/` that the harness reads in a test: the published checksums of the data (`table_tpcc.check_data`).
PUBLISHED_MANIFEST = os.path.join(os.path.dirname(HERE), "datasets", "manifest.json")
ID_FILE_ENV = "MMDB_CONTAINER_ID_FILE"  # set in the container: the file `docker run --cidfile` wrote its full ID to
FORWARDED = re.compile(r"^(MMDB_|HUMEMOPS_JOB$|HUMEMDB|TABLELANES_|[A-Z]*LANE[A-Z]*_|KV_|PYTHON|OMP_|OPENBLAS_|MKL_)")
KILL_TIMEOUT_S = 30
# as `nice` does: a refused priority raise is a warning, and the command still runs
NICE = """import os,sys
try:os.nice(int(sys.argv[1]))
except PermissionError as e:print("nice:",e,file=sys.stderr,flush=True)
os.execvp(sys.argv[2],sys.argv[2:])"""
AFFINITY = (
    "import os,sys;cpus=[c for p in sys.argv[1].split(',') for a,_,b in [p.partition('-')] for c in range(int(a),int(b or a)+1)];"
    "os.sched_setaffinity(0,cpus);os.execvp(sys.argv[2],sys.argv[2:])"
)
ELASTIC_CLIS = {
    "document_cli.py": "document_engines",
    "text_search_cli.py": "text_search_engines",
}  # each has its own image override
LIFECYCLE_CLI = "lifecycle_cli.py"  # its own engine registry (`lifecycle_engines`): a class with `child` starts its server in the test's container
REDIS_CLIS = {"key_value_cli.py": "key_value_engines", "time_series_cli.py": "time_series_engines"}
# The lane CLIs that run the HumemDB server setup (`humemdb_server`).
HUMEMDB_SERVER_CLIS = (
    "document_cli.py",
    "key_value_cli.py",
    "graph_cli.py",
    "table_cli.py",
    "time_series_cli.py",
    "text_search_cli.py",
    "cross_model_cli.py",
)
# The lane CLIs whose PostgreSQL tests run in one container. They share `table_engines.PostgresEngine`.
POSTGRES_CLIS = (
    "table_cli.py",
    "document_cli.py",
    "key_value_cli.py",
    "time_series_cli.py",
    "text_search_cli.py",
    "cross_model_cli.py",  # its own image (pgvector) and `/dev/shm`
)
CROSS_MODEL_CLI = "cross_model_cli.py"


# TimescaleDB, in the time-series lane only. Its image has no glibc either.
TIMESCALE_CLI = "time_series_cli.py"


# The lane CLIs that run MongoDB, Neo4j, SurrealDB or ArangoDB, and the registry of each: every MongoDB class starts `mongod` in the test's container (`mongo_server`).
MONGO_CLIS = {
    "table_cli.py": "table_engines",
    "document_cli.py": "document_engines",
    "key_value_cli.py": "key_value_engines",
    "time_series_cli.py": "time_series_engines",
    "text_search_cli.py": "text_search_engines",
    "graph_cli.py": "graph_engines",
    "cross_model_cli.py": "cross_model_engines",
}
MONGO_BACKENDS = ("mongodb", "mongodb_text", "mongodb_search")

# The same for ArangoDB (`arango_server`). Its image has no glibc, so its container is the image with that runtime beside it (`glibc_image`).
ARANGO_BACKENDS = ("arangodb",)

# The same for Neo4j (`neo4j_server`). The lifecycle lane finds it by `child`, as its other servers.
NEO4J_BACKENDS = ("neo4j", "composed_qdrant_neo4j_sqlite")

# The same for SurrealDB (`surreal_server`). The embedded classes have names of their own (`surrealdb_embedded`) and are not here.
SURREAL_BACKENDS = ("surrealdb", "surrealdb_server")

# The served ArcadeDB classes of both builds (`arcadedb_process`), and the registry of each lane that has them. Their container is the server's image with a glibc
# runtime beside it (`glibc_image`): the server images have none for the driver's Python.
ARCADE_CLIS = {
    "document_cli.py": "document_engines",
    "key_value_cli.py": "key_value_engines",
    "time_series_cli.py": "time_series_engines",
    "text_search_cli.py": "text_search_engines",
    "graph_cli.py": "graph_engines",
    "cross_model_cli.py": "cross_model_engines",
}
ARCADE_BACKENDS = tuple(
    f"arcadedb_server{build}{view}" for build in ("", "_native") for view in ("", "_nogav")
)  # `_nogav`: the graph lane's arm without its view


def image_for(cli, backend):
    """The image of the one container of a test of `backend` under the lane CLI `cli`, or None when it has not moved into one container."""
    if os.path.basename(cli or "") == LIFECYCLE_CLI:
        cls = importlib.import_module("lifecycle_engines").ENGINES.get(backend)
        if not hasattr(cls, "child"):
            return None
        glibc = getattr(cls, "ARCADEDB_BUILD", "") or getattr(cls, "NEEDS_GLIBC", False)  # an image without one
        return glibc_image.tag(cls.IMAGE) if glibc else cls.IMAGE
    if backend in ARCADE_BACKENDS and os.path.basename(cli or "") in ARCADE_CLIS:
        engines = importlib.import_module(ARCADE_CLIS[os.path.basename(cli)])
        image = getattr(engines.ENGINES.get(backend), "IMAGE", None)
        return glibc_image.tag(image) if image else None
    if backend in ARANGO_BACKENDS and os.path.basename(cli or "") in MONGO_CLIS:
        engines = importlib.import_module(MONGO_CLIS[os.path.basename(cli)])
        image = getattr(engines.ENGINES.get(backend), "IMAGE", None)
        return glibc_image.tag(image) if image else None
    if backend in MONGO_BACKENDS + NEO4J_BACKENDS + SURREAL_BACKENDS and os.path.basename(cli or "") in MONGO_CLIS:
        engines = importlib.import_module(MONGO_CLIS[os.path.basename(cli)])
        return getattr(engines.ENGINES.get(backend), "IMAGE", None)  # a stub, and a name the lane has not, has none
    if backend == "humemdb_server" and os.path.basename(cli or "") in HUMEMDB_SERVER_CLIS:
        return importlib.import_module("humemdb_server").IMAGE
    if backend == "timescaledb" and os.path.basename(cli or "") == TIMESCALE_CLI:
        return glibc_image.tag(importlib.import_module("time_series_engines").ENGINES[backend].IMAGE)
    if backend == "postgresql" and os.path.basename(cli or "") in POSTGRES_CLIS:
        if os.path.basename(cli) == CROSS_MODEL_CLI:
            return importlib.import_module("cross_model_engines").ENGINES[backend].IMAGE
        import table_engines

        return table_engines.PG_IMAGE
    if backend == "redis" and os.path.basename(cli or "") in REDIS_CLIS:
        return importlib.import_module(REDIS_CLIS[os.path.basename(cli)]).ENGINES[backend].IMAGE
    if backend == "elasticsearch" and os.path.basename(cli or "") in ELASTIC_CLIS:
        engines = importlib.import_module(ELASTIC_CLIS[os.path.basename(cli)])
        return engines.ENGINES[backend].IMAGE
    return None


def shm_bytes(cli, backend, mem_gb, cores):
    """`/dev/shm` of the test's one container: `table_engines.PG_TABLE_SHM_BYTES`, or what the database's class asks (the cross-model PostgreSQL's index build)."""
    import table_engines

    if backend == "postgresql" and os.path.basename(cli or "") == CROSS_MODEL_CLI:
        return importlib.import_module("cross_model_engines").ENGINES[backend].shm_bytes(mem_gb, cores)
    return table_engines.PG_TABLE_SHM_BYTES


def bind(source, target, *, writable=False):
    # Docker parses --mount as CSV, including the src= prefix.
    escaped = str(source).replace('"', '""')
    destination = f"dst={target}"
    if any(c in str(target) for c in ',"'):
        destination = '"' + destination.replace('"', '""') + '"'
    mode = "" if writable else ",readonly"
    return ["--mount", f'type=bind,"src={escaped}",{destination}{mode}']


def mounted_form(arg):
    """`arg`, a word of the command or a value of its environment, with every path that has a `..` collapsed as the mounts collapse it (`os.path.abspath`): in the
    container only the folders of the collapsed paths exist, so a `..` through a folder that is not mounted cannot be followed. Takes a path, `--flag=path`,
    `KEY=path`, and JSON (the cell, a pending check) with paths among its strings."""

    def walk(v):
        if isinstance(v, dict):
            return {k: walk(x) for k, x in v.items()}
        return [walk(x) for x in v] if isinstance(v, list) else mounted_form(v) if isinstance(v, str) else v

    if arg.startswith(("{", "[")):
        try:
            value = json.loads(arg)
        except ValueError:
            pass
        else:
            changed = walk(value)
            return arg if changed == value else json.dumps(changed)
    flag, sep, path = arg.partition("=")
    if not sep or os.sep in flag:
        flag, sep, path = "", "", arg
    return flag + sep + os.path.abspath(path) if ".." in path.split(os.sep) else arg


def confinement(cpus, *, cores=None):
    """The `docker run` or `docker create` flags of the one container of a test, beside its memory limit (`hostjob.memory_flags`): placement, CPU quota, no
    privileges, the caller's user."""
    cpu = list(hostjob.container_cpu_flags(cpus))
    if cores is not None:  # the driver that launches knows the share; its own environment does not carry it
        cpu[cpu.index("--cpu-quota") + 1] = str(cores * hostjob.CPU_PERIOD_US)
    return [
        *cpu,
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--user",
        f"{os.getuid()}:{os.getgid()}",
    ]


def python_paths(python, run=subprocess.run):
    """The folders the interpreter `python` needs, as it names them: its environment, its installation and every folder of its `sys.path`."""
    code = "import json,sys;print(json.dumps([sys.prefix,sys.base_prefix,*[p for p in sys.path[1:] if p]]))"
    out = run([python, "-c", code], capture_output=True, text=True, check=True).stdout
    paths = json.loads(out.strip().splitlines()[-1])
    if os.path.islink(python) and os.path.isabs(os.readlink(python)):
        paths.append(os.path.dirname(os.path.dirname(os.readlink(python))))  # the path the venv's link names
    if any(p == "/usr" or p.startswith("/usr/") for p in paths[:2]):
        raise ValueError(f"{python} is the system's Python: a test in one container needs a uv-managed one")
    return [p for p in dict.fromkeys(paths) if os.path.isdir(p)]


def linked_folders(root, depth=2):
    """The targets of the links in `root` (to `depth`) that point outside it: a data folder can link into a shared dataset folder."""
    real, found, level = os.path.realpath(root), [], [root]
    for _ in range(depth):
        following = []
        for folder in level:
            with os.scandir(folder) as entries:
                for e in entries:
                    if e.is_symlink():
                        target = os.path.realpath(e.path)
                        if os.path.exists(target) and not Path(target).is_relative_to(real):
                            found.append(os.readlink(e.path) if os.path.isabs(os.readlink(e.path)) else target)
                    elif e.is_dir():
                        following.append(e.path)
        level = following
    return list(dict.fromkeys(found))


def placed(argv, *, nice=None, taskset=None, which=shutil.which):
    """`argv` behind `taskset -c` and `nice -n`, as a process starts one in the test's container. Where the image has no such programs (SurrealDB's: libraries and the server only),
    the Python of `argv` does the same and then runs it, in the same process."""
    for tool, value, code in (("taskset", taskset, AFFINITY), ("nice", nice, NICE)):
        if value is None or value == "":
            continue
        if which(tool):
            argv = [tool, "-c" if tool == "taskset" else "-n", str(value), *argv]
        else:
            argv = [sys.executable, "-c", code, str(value), *argv]
    return argv


def command(argv, *, image, cidfile, cpus, memory_mib, cores, python, env, rw, ro=(), labels=(), shm_bytes=None):
    """The `docker run` that runs `argv` (which starts `python`, possibly behind `nice` and `taskset`) as the one container of a test. `env` is the environment the
    command would have had as a process of the host; the harness's own variables go in. `rw` and `ro` are host folders, mounted at the same paths (`cidfile` is in one
    of `rw`). The container is
    kept after it ends (its `State.OOMKilled` is evidence): the caller removes it."""
    import row_provenance

    glibc_image.ensure(image)
    mounts, cidfile = [], mounted_form(cidfile)
    if argv[0] == "nice":  # an image may have no `nice` (SurrealDB's, under any name): the Python of the run does it
        argv = [python, "-c", NICE, argv[2], *argv[3:]]
    readable = [HERE, *ro, *(t for f in ro for t in linked_folders(os.path.abspath(f))), *python_paths(python)]
    writable = [os.path.abspath(p) for p in rw]
    for p in dict.fromkeys(os.path.abspath(p) for p in readable):
        if p not in writable:
            mounts += bind(os.path.realpath(p), p)
    if os.path.isfile(PUBLISHED_MANIFEST):
        mounts += bind(os.path.realpath(PUBLISHED_MANIFEST), PUBLISHED_MANIFEST)
    for p in dict.fromkeys(writable):
        mounts += bind(os.path.realpath(p), p, writable=True)
    inner = {k: mounted_form(v) for k, v in env.items() if FORWARDED.match(k)}
    inner.update(
        {
            "HOME": "/tmp",
            "NO_PROXY": "127.0.0.1",
            "no_proxy": "127.0.0.1",
            ID_FILE_ENV: cidfile,
            hostjob.HELPER_CPUS_ENV: str(cpus),
        }
    )
    commit = row_provenance.harness_commit()
    if commit:  # the checkout's .git is not in the container
        inner[row_provenance.ENV] = commit
    inner.pop(hostjob.DRIVER_SCOPE_ENV, None)  # `adopt` sets it from the container's own ID
    inner.pop(hostjob.NO_QUOTA_ENV, None)  # the container has a quota
    return [
        "docker",
        "run",
        *hostjob.JOB_LABEL,
        *(x for label in labels for x in ("--label", label)),
        *hostjob.memory_flags(f"{int(memory_mib)}m"),
        *confinement(cpus, cores=cores),
        *(("--shm-size", str(shm_bytes)) if shm_bytes else ()),
        "--network=none",
        "--hostname",
        platform.node(),  # a row names the host it was measured on, not the container
        "--add-host",
        f"{platform.node()}:127.0.0.1",  # and it resolves without a network (Neo4j looks its own name up at start)
        "--pid=host",
        "--cgroupns=host",
        "--cidfile",
        cidfile,
        "--workdir",
        os.getcwd(),  # a relative path of the command still names the mounted folder
        *(x for k, v in inner.items() for x in ("--env", f"{k}={v}")),
        *mounts,
        "--entrypoint",
        mounted_form(argv[0]),
        image,
        *map(mounted_form, argv[1:]),
    ]


def inside():
    return ID_FILE_ENV in os.environ


def adopt(environ=os.environ, cgroup="/proc/self/cgroup"):
    """In the container: name its own cgroup as the driver's scope, so the checks of a budget read it. Docker's two drivers name it differently."""
    cid = Path(environ[ID_FILE_ENV]).read_text().strip()
    if not re.fullmatch("[0-9a-f]{64}", cid):
        raise ValueError(f"invalid container ID in {environ[ID_FILE_ENV]}")
    (own,) = (line[3:] for line in Path(cgroup).read_text().splitlines() if line.startswith("0::"))
    if own.strip("/") not in [d.format(cid=cid) for d in memory_peak.DOCKER_SCOPE_DIRS]:
        raise ValueError(f"this process is in the cgroup {own}, not in that of the container {cid}")
    environ[hostjob.DRIVER_SCOPE_ENV] = os.path.basename(own)


def container_id(cidfile):
    """The ID of the container of `cidfile`, or None while docker has not written it."""
    try:
        cid = Path(cidfile).read_text().strip()
    except OSError:
        return None
    return cid if re.fullmatch("[0-9a-f]{64}", cid) else None


def peak_mib(cidfile):
    cid = container_id(cidfile)
    return memory_peak.container_peak_mib(cid) if cid else None


def split_mib(cidfile):
    cid = container_id(cidfile)
    return memory_peak.container_split_mib(cid) if cid else {}


def end(cidfile, run=subprocess.run):
    """Kill the container: a signal to the `docker run` client does not end it, and its processes are not below that client. A daemon that does not answer within
    `KILL_TIMEOUT_S` must not hold the caller (the queue's loop): the container stays for the cleanup by its label."""
    cid = container_id(cidfile)
    if cid:
        try:
            run(["docker", "kill", cid], capture_output=True, timeout=KILL_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            print(f"docker kill {cid[:12]} did not answer within {KILL_TIMEOUT_S} s", flush=True)


def pidfd_open(pid):
    """A pidfd for `pid`. Some Python builds (the standalone 3.12 among them) lack `os.pidfd_open`; the syscall numbers 434 and 424 are the same on x86-64 and arm64."""
    if hasattr(os, "pidfd_open"):
        return os.pidfd_open(pid)
    import ctypes

    fd = ctypes.CDLL(None, use_errno=True).syscall(434, pid, 0)
    if fd < 0:
        e = ctypes.get_errno()
        raise OSError(e, os.strerror(e))
    return fd


def pidfd_send_signal(fd, sig):
    if hasattr(signal, "pidfd_send_signal"):
        return signal.pidfd_send_signal(fd, sig)
    import ctypes

    if ctypes.CDLL(None, use_errno=True).syscall(424, fd, int(sig), None, 0) < 0:
        e = ctypes.get_errno()
        raise OSError(e, os.strerror(e))


def _stat(pid, proc="/proc"):
    """(state, parent pid) of `pid`, or None when it is gone."""
    try:
        fields = Path(f"{proc}/{pid}/stat").read_bytes().rsplit(b")", 1)[1].split()  # a task name is any bytes
    except OSError:
        return None
    return fields[0].decode(), int(fields[1])


def _signal(fd, sig):
    try:
        pidfd_send_signal(fd, sig)
    except ProcessLookupError:
        pass


def kill_tree(process, timeout=60):
    """SIGKILL of the server `process` and of every process below it, the fault that `docker kill` is for a server in a container of its own: no handler runs, so
    nothing is flushed, and the page cache stays. A process group is not enough (PostgreSQL's backends each start a session of their own). All are stopped first, so
    that none of them sees another die and does anything about it, and the call returns when all of them are gone: nothing holds the files or the shared memory
    that the next start needs. Returns (their pids, the `time.time()` of the server's own kill)."""
    if process.poll() is not None:
        raise RuntimeError(f"the server had ended before the kill (exit {process.returncode})")
    tree, fds = [process.pid], []
    process.send_signal(signal.SIGSTOP)
    deadline = time.monotonic() + timeout
    try:
        grown = True
        while grown:
            grown = False
            # SIGSTOP takes effect later: a fork under way can still add a child until its parent reads as stopped
            while any((_stat(pid) or ("Z",))[0] not in "TtZX" for pid in tree):
                if time.monotonic() > deadline:
                    raise RuntimeError(f"processes of the server did not stop in {timeout} s")
                time.sleep(0.001)
            for name in os.listdir("/proc"):
                if not name.isdigit() or int(name) in tree:
                    continue
                stat = _stat(name)
                if not stat or stat[1] not in tree:
                    continue
                # The number can be reused before a signal is sent (the container shares the host's process numbers): hold it with a pidfd and check it again
                try:
                    fd = pidfd_open(int(name))
                except ProcessLookupError:
                    continue
                stat = _stat(name)
                if not stat or stat[1] not in tree:
                    os.close(fd)
                    continue
                fds.append(fd)
                _signal(fd, signal.SIGSTOP)
                tree.append(int(name))
                grown = True
        for fd in reversed(fds):
            _signal(fd, signal.SIGKILL)
    finally:
        for fd in fds:
            os.close(fd)
    killed_at = time.time()
    process.kill()
    process.wait(timeout)
    deadline = time.monotonic() + timeout
    while any((_stat(pid) or ("Z",))[0] not in "ZX" for pid in tree[1:]):
        if time.monotonic() > deadline:
            raise RuntimeError(f"processes of the server are still running {timeout} s after the kill")
        time.sleep(0.01)
    return tree, killed_at


def remove_shared_memory(pids, prefix=None, shm="/dev/shm"):
    """What `docker start` gives a restarted container and a child server does not get: a new shared memory. Removes the System V segments that the killed
    processes `pids` made, and, in the test's one container only (its `/dev/shm` holds no other test's), the files of `/dev/shm` whose names start with `prefix`."""
    libc = ctypes.CDLL(None, use_errno=True)
    for line in Path("/proc/sysvipc/shm").read_text().splitlines()[1:]:
        fields = line.split()
        if int(fields[4]) in pids:  # cpid, the creator
            libc.shmctl(int(fields[1]), 0, None)  # IPC_RMID
    if prefix and inside():
        for path in Path(shm).glob(prefix + "*"):
            path.unlink(missing_ok=True)


def stop_server(process, sig=signal.SIGTERM, timeout=600):
    """Ask a server that the driver started to stop, and wait. False when it had to be killed."""
    if process.poll() is None:
        process.send_signal(sig)
    try:
        process.wait(timeout)
    except subprocess.TimeoutExpired:
        if process.poll() is None:
            kill_tree(process)  # and what it started: the server may be a script that runs two processes
        process.wait()
        return False
    return True
