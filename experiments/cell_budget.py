"""Read the live cgroup v2 budget for the process roots of one test, from the host."""

import argparse
import json
import os
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hostjob


class Rejected(ValueError):
    """A placement or limit check rejected a process before it could run the workload."""


class ProcessChanged(ValueError):
    """A different process reused a PID during verification."""


def _group(raw):
    if not raw.startswith("/") or raw.startswith("//") or ".." in Path(raw).parts or str(Path(raw)) != raw:
        raise ValueError(f"invalid host cgroup {raw!r}")
    return Path(raw)


def _member(proc, pid):
    base = proc / str(pid)
    # The command name in stat can contain spaces and closing parentheses.
    stat = (base / "stat").read_text(errors="surrogateescape").rsplit(")", 1)[-1].split()
    if len(stat) < 20 or stat[0] in ("X", "Z"):
        raise ValueError(f"PID {pid} is not live")
    groups = (base / "cgroup").read_bytes().decode(errors="surrogateescape").split("\n")
    (group,) = (line[3:] for line in groups if line.startswith("0::"))
    fields = (base / "status").read_bytes().decode(errors="surrogateescape").split("\n")
    (tgid,) = (int(line.split(":", 1)[1]) for line in fields if line.startswith("Tgid:"))
    if tgid != pid:
        raise ValueError(f"PID {pid} is a thread of process {tgid}")
    (mask,) = (line.split(":", 1)[1].strip() for line in fields if line.startswith("Cpus_allowed_list:"))
    return {"pid": pid, "start_ticks": int(stat[19]), "group": str(_group(group)), "cpus": mask}


def _cpus(mask):
    result = set()
    for part in mask.split(","):
        if not re.fullmatch(r"[0-9]{1,6}(-[0-9]{1,6})?", part):
            raise ValueError(f"invalid CPU list {mask!r}")
        lo, _, hi = part.partition("-")
        if int(lo) > int(hi or lo):
            raise ValueError(f"invalid CPU range {part!r}")
        result.update(range(int(lo), int(hi or lo) + 1))
    return result


def _limits(root, group, *, child=False):
    directory = root / group.relative_to("/")
    # A descendant can inherit the cell limits without having its own controller files.
    enabled = (directory.parent / "cgroup.subtree_control").read_text().split() if child else ["cpu", "memory"]
    directory.stat()
    return {
        key: (directory / key).read_text().strip()
        for key in ("cpu.max", "memory.max", "memory.high")
        if key.partition(".")[0] in enabled
    }


def check(args, proc=Path("/proc"), root=Path("/sys/fs/cgroup")):
    """Return evidence only on success. Never infer the budget from the observed limits."""
    parent = _group(args.parent)
    docker = re.fullmatch(
        r"/system\.slice/docker-[0-9a-f]{64}\.scope|/docker/[0-9a-f]{64}", args.parent
    )  # either Docker cgroup driver
    if not docker and not re.fullmatch(r"mmdb-[\w.-]+\.(scope|slice)", parent.name):
        raise ValueError("expected a dedicated mmdb scope or slice, or the cgroup of a Docker container")
    if len(args.client) != args.clients or len(args.server) != args.servers:
        raise ValueError("missing or extra client or server processes")
    pids = args.client + args.server
    if len(set(pids)) != len(pids) or min(pids) <= 0 or args.clients < 1:
        raise ValueError("expected distinct positive PIDs and at least one client")
    mask = _cpus(args.cpus)
    if not 0 < args.cores <= len(mask) or args.memory_mib <= 0:
        raise ValueError("invalid CPU or memory budget")
    members = [_member(proc, pid) for pid in pids]
    others = set(parent.parents) - {Path("/")}
    for member in members:
        group = Path(member["group"])
        if not group.is_relative_to(parent):
            raise Rejected(f"PID {member['pid']} in {group} is outside {parent}")
        if _cpus(member["cpus"]) != mask:
            raise Rejected(f"PID {member['pid']} has CPU mask {member['cpus']}, expected {args.cpus}")
        while group != parent:
            others.add(group)
            group = group.parent

    period = hostjob.CPU_PERIOD_US
    memory = args.memory_mib * 2**20
    limits = _limits(root, parent)
    for key in ("memory.swap.max", "memory.swap.current"):
        limits[key] = (root / parent.relative_to("/") / key).read_text().strip()
    expected = {
        "cpu.max": f"{args.cores * period} {period}",
        "memory.max": str(memory),
        "memory.swap.max": "0",
        "memory.swap.current": "0",
    }
    for key, value in expected.items():
        if limits[key] != value:
            raise Rejected(f"{parent}/{key} is {limits[key]!r}, expected {value!r}")
    for group in sorted(others):
        other = _limits(root, group, child=group.is_relative_to(parent))
        quota, interval = other.get("cpu.max", "max 1").split()
        if int(interval) <= 0 or (quota != "max" and int(quota) < args.cores * int(interval)):
            raise Rejected(f"tighter cpu.max in {group}")
        for key in ("memory.max", "memory.high"):
            if other.get(key, "max") != "max" and int(other[key]) < memory:
                raise Rejected(f"tighter {key} in {group}")
    if limits["memory.high"] != "max" and int(limits["memory.high"]) < memory:
        raise Rejected(f"tighter memory.high in {parent}")
    after = [_member(proc, pid) for pid in pids]
    if any(a["start_ticks"] != b["start_ticks"] for a, b in zip(members, after)):
        raise ProcessChanged("process identity changed during the check")
    if members != after:
        raise Rejected("process membership or placement changed during the check")
    return {
        "parent": args.parent,
        "limits": limits,
        "clients": members[: args.clients],
        "servers": members[args.clients :],
    }


def check_driver(
    env, pid, proc=Path("/proc"), root=Path("/sys/fs/cgroup"), *, memory_key="TABLELANES_MEM_LIMIT_MB", server_pid=None
):
    """Verify the run-one process and, when supplied, a server in the same scope."""
    expected = env[hostjob.DRIVER_SCOPE_ENV]
    parent = _member(proc, pid)["group"]
    named = expected.endswith(".scope") or re.fullmatch(
        "[0-9a-f]{64}", expected
    )  # the latter: Docker's cgroupfs driver
    if not named or Path(parent).name != expected:
        raise Rejected(f"driver is in {parent}, expected {expected}")
    cpus = env[hostjob.HELPER_CPUS_ENV]
    args = argparse.Namespace(
        parent=parent,
        cpus=cpus,
        cores=int(env.get(hostjob.CELL_CORES_ENV, hostjob.cpus_in(cpus))),
        memory_mib=int(env[memory_key]),
        clients=1,
        client=[pid],
        servers=int(server_pid is not None),
        server=[] if server_pid is None else [server_pid],
    )
    evidence = check(args, proc, root)
    result = {"group": evidence["parent"], "cpus": evidence["clients"][0]["cpus"], "limits": evidence["limits"]}
    if server_pid is not None:
        result["server"] = evidence["servers"][0]
    return result


def scoped_pair(server_pid):
    """A lost budget reading is a host failure. A lost database is an execution error."""
    try:
        return check_driver(os.environ, os.getpid(), server_pid=server_pid)
    except (Rejected, ProcessChanged):
        raise
    except (OSError, KeyError, ValueError) as exc:
        # If the server exited, let its missing /proc entry or zombie state
        # reach the normal engine error path instead of blaming the host.
        _member(Path("/proc"), server_pid)
        raise Rejected(f"cannot verify shared budget: {exc}") from exc


def driver_fields(*, memory_key="TABLELANES_MEM_LIMIT_MB"):
    if hostjob.DRIVER_SCOPE_ENV not in os.environ:
        return {}
    return {"driver_budget": check_driver(os.environ, os.getpid(), memory_key=memory_key)}


def shared_fields(row, *, separate):
    """What a measured row says about its budget (mmdbbench#1112). `budget_shared` is true only when the driver's scope was verified, read again after the
    database opened, and no database process runs outside it (`separate`: a server that has its own limit). Anything else is a different allowance: the
    driver and each server container have their own, so the row stays out of an equal-budget comparison."""
    return {"budget_shared": row.get("driver_budget_rechecked") is True and not separate}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent", required=True, help="dedicated scope or slice path from the cgroup root")
    parser.add_argument("--cpus", required=True, help="common CPU list, e.g. 0-7")
    for option in ("cores", "memory-mib", "clients", "servers"):
        parser.add_argument("--" + option, required=True, type=int)
    parser.add_argument("--client", action="append", type=int, required=True, help="one host PID per client process")
    parser.add_argument("--server", action="append", type=int, default=[], help="one host PID per service process")
    args = parser.parse_args(argv)
    try:
        evidence = check(args)
    except (OSError, ValueError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1
    print(json.dumps({"ok": True, **evidence}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
