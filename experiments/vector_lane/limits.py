"""The time limits of the vector lane, enforced from outside the process that does the work (humemai/mmdbbench#866). The figures and the supervisors are the shared
ones of `table_lanes/table_core.py`: one load with its index build under `core.load_cap_s` (1 h at the small size), one query under `core.CAP_S` (300 s), equal for
every engine. This module only wires the lane's own steps to them."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "table_lanes"))
import table_core as core  # noqa: E402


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
    and `load_over_cap_<name>.json` written in `work`, which the later phases read as over cap instead of trying again."""
    os.makedirs(work, exist_ok=True)
    return core.load_supervised(work, name, store, spec.id, body, size=spec.size)


def over_cap_record(work, name):
    """The over-cap record of this build ({error, cap_s, ...}), or None when the build did not pass the cap."""
    return core.load_over_cap(work, name)


def over_cap_error(work, name):
    """The text of the over-cap record of this build, or None when the build did not pass the cap."""
    rec = over_cap_record(work, name)
    return None if rec is None else rec["error"]
