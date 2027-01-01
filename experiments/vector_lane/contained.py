"""A served arm of the vector lane: its server is in one container with its client (humemai/mmdbbench#1112). The cell's command runs again in the
server's pinned image (`one_container`), the server is a child of that process (`engines.ServedEngine`), and both share one CPU quota and one memory ceiling,
the one the server's own container had.

The outer process only waits. The container carries the labels of `containers.owner_labels` with this process as its owner, so the sweep and the
out-of-memory questions of the queue (`containers.oom_under`) find it."""

import os
import re
import shutil
import signal
import subprocess
import sys
import time
import uuid

from . import containers

import glibc_image  # noqa: E402  (`containers` puts experiments/ on the path)
import hostjob  # noqa: E402
import memory_peak  # noqa: E402
import one_container  # noqa: E402
from shared_queue import format_cpus  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CIDFILE_ENV = "VECLANE_CIDFILE"  # the queue names the file, to read the container's peak while the run lasts
SERVER_DIR_ENV = "VECLANE_SERVER_DIR"  # the server's data, removed with the container
IMAGE_ID_ENV = "VECLANE_IMAGE_ID"  # a row names the image it ran in; there is no docker inside
BOOT = (
    "import sys; sys.path.insert(0, sys.argv[1]); from vector_lane.__main__ import main; sys.exit(main(sys.argv[2:]))"
)
POLL_S = 0.5
SERVERS = (
    "vector_lane-servers"  # the folder of the work folder that holds nothing but the server data of these launchers
)
OWNED = re.compile(r"(\d+)-(\d+)-[0-9a-f]{8}")  # `<pid>-<start time>-<id>` of the launcher that made it


def sweep_server_dirs(workdir):
    """Remove the server data of a launcher that is gone: one that was killed could not remove it."""
    root = os.path.join(os.path.abspath(workdir), SERVERS)
    for name in os.listdir(root) if os.path.isdir(root) else ():
        owner = OWNED.fullmatch(name)
        if owner and not containers.owner_alive(int(owner[1]), owner[2]):
            shutil.rmtree(os.path.join(root, name), ignore_errors=True)


def run(argv, engine_cls, *, cpus, mem_gib, workdir, data_root, writable=(), readable=(), run_cmd=subprocess.run):
    """`python -m vector_lane *argv` as the one container of a test of `engine_cls`. Returns (the exit code, whether it ran out of memory, its peak in MiB)."""
    cpus = cpus or os.environ.get("VECLANE_CPUS") or format_cpus(sorted(os.sched_getaffinity(0)))
    cap = int(mem_gib * 1024)
    limit = min(int(os.environ.get("VECLANE_MEM_LIMIT_MB") or cap), cap)
    cores = hostjob.cores_of(cpus)
    os.makedirs(workdir, exist_ok=True)
    containers.sweep_dead_owners(run_cmd)  # the container of a killed launcher first, then its data
    sweep_server_dirs(workdir)
    if "--cpus" not in argv:
        argv = [*argv, "--cpus", cpus]  # the engine sizes its pools from the placement, not from the host's processors
    name = uuid.uuid4().hex[:8]
    cidfile = os.environ.get(CIDFILE_ENV) or os.path.join(os.path.abspath(workdir), f"cell-{name}.cid")
    me = os.getpid()
    server_dir = os.path.join(os.path.abspath(workdir), SERVERS, f"{me}-{containers.pid_start(me)}-{name}")
    server_image = engine_cls.container_image
    inspect = ["docker", "image", "inspect", "-f", "{{.Id}}", server_image]
    image_id = run_cmd(inspect, capture_output=True, text=True)
    if not image_id.stdout.strip():  # a host that has not run it yet
        run_cmd(["docker", "pull", server_image], capture_output=True, text=True)
        image_id = run_cmd(inspect, capture_output=True, text=True)
    image = server_image
    if (
        engine_cls.NEEDS_GLIBC
    ):  # `one_container.command` builds it where this host has none; the row still names the server's image
        image = glibc_image.tag(server_image)
    elif engine_cls.NEEDS_LIBZ:
        image = glibc_image.tag(server_image, glibc_image.LIBZ_DOCKERFILE)
    env = {
        **os.environ,
        "VECLANE_MEM_LIMIT_MB": str(limit),
        "TABLELANES_MEM_LIMIT_MB": str(limit),  # the name the check of a child server reads (`cell_budget.scoped_pair`)
        SERVER_DIR_ENV: server_dir,
        IMAGE_ID_ENV: image_id.stdout.strip(),
    }
    log = os.environ.get("VECLANE_SERVER_LOG")  # the server writes it from inside, wherever it points
    logs = [os.path.dirname(os.path.abspath(log))] if log else []
    command = one_container.command(
        [sys.executable, "-c", BOOT, HERE, *argv],
        image=image,
        cidfile=cidfile,
        cpus=cpus,
        cores=cores,
        memory_mib=limit,
        python=sys.executable,
        env=env,
        rw=[workdir, os.path.dirname(cidfile), *writable, *logs],
        ro=[data_root, *readable],
        labels=containers.owner_labels()[1::2],
        shm_bytes=engine_cls.shm_size(mem_gib, cores),
    )
    sys.stdout.flush()
    proc = subprocess.Popen(command)
    stops = (signal.SIGTERM, signal.SIGINT, signal.SIGHUP)
    old = {n: signal.signal(n, lambda signum, frame: proc.send_signal(signum)) for n in stops}
    watch = memory_peak.Watch(cidfile, read=one_container.peak_mib)
    oom = False
    try:
        while proc.poll() is None:
            watch.poll()
            time.sleep(POLL_S)
    finally:
        for n, handler in old.items():
            signal.signal(n, handler)
        one_container.end(cidfile)
        cid = one_container.container_id(cidfile)
        if cid:
            oom = containers.oomed(cid, run_cmd)
            run_cmd(["docker", "rm", "-f", "-v", cid], capture_output=True)
            os.remove(cidfile)
        shutil.rmtree(server_dir, ignore_errors=True)
    return proc.returncode, oom, watch.peak_mib
