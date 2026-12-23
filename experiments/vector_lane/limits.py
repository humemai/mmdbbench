"""The time limits of the vector lane, enforced from outside the process that does the work (humemai/mmdbbench#866). The figures and the supervisors are the shared
ones of `table_lanes/table_core.py`: one load with its index build under `core.load_cap_s` (1 h at the small size), one query under `core.CAP_S` (300 s), equal for
every engine. This module only wires the lane's own steps to them."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "table_lanes"))
import table_core as core  # noqa: E402

from . import containers  # noqa: E402


def load_cap_s(spec):
    """The limit of the load with its index build of a cell, in seconds (3,600 at the small size), or None."""
    return core.load_cap_s(spec.id, spec.size)


def cell_limit_s(spec):
    """The limit of the whole cell, in seconds (3,600 at the small size), or None. It is apart from the load limit: a cell is over its limit when either passes (#881)."""
    return core.cell_limit_s(spec.id, spec.size)


def client_wait_s():
    """How long a client waits for one reply of a served engine: longer than every limit enforced from outside at any size, plus the supervisor's grace, so that a long call is
    ended by the driver as `over cap` and never turns into a client timeout that reads as an `error` (#881)."""
    figures = [*core.LOAD_CAP_S_BY_SIZE.values(), *core.CELL_LIMIT_S_BY_SIZE.values(), core.CAP_S]
    return max(f for f in figures if f) + 2 * core.CAP_GRACE_S


class OverCap(Exception):
    """A step of a cell passed its cap: the row says `over cap` with the reason, and the run is not data. `cap_s` is the cap that was passed (a query's or a load's)."""

    def __init__(self, message, cap_s=None):
        super().__init__(message)
        self.cap_s = core.CAP_S if cap_s is None else cap_s


def load_name(arm, ds_id):
    return f"{arm}.{ds_id}"


def build_supervised(work, name, store, spec, body):
    """One build (load and index) under the shared load cap, enforced from outside (`core.load_supervised`). The size is the dataset's own (`small` for every
    dataset of the lane today; a size with no figure has no limit, as in the other lanes). A build past the cap: its process group killed, its partial store removed,
    and `load_over_cap_<name>.json` written in `work`, which the later phases read as over cap instead of trying again. A build whose server was killed for memory
    is on file as `out of memory` (#952)."""
    os.makedirs(work, exist_ok=True)
    before = {cid for cid, _, _ in containers.labelled()}  # the build's own containers are the ones that come after

    def server_oom(group):
        # the owner is gone, or it is of the build's process group `group` and still on its way out (a grandchild of the supervisor is not waited for)
        return any(
            cid not in before
            and (not containers.owner_alive(int(owner), start) or containers.group_of(int(owner)) == group)
            and containers.oomed(cid)
            for cid, owner, start in containers.labelled()
            if owner.isdigit()
        )

    return core.load_supervised(work, name, store, spec.id, body, size=spec.size, server_oom=server_oom)


def over_cap_record(work, name):
    """The over-cap record of this build ({error, cap_s, ...}), or None when the build did not pass the cap."""
    return core.load_over_cap(work, name)


def over_cap_error(work, name):
    """The text of the over-cap record of this build, or None when the build did not pass the cap."""
    rec = over_cap_record(work, name)
    return None if rec is None else rec["error"]
