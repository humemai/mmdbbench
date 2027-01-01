"""The one HumemDB version every lane's HumemDB class runs (humemai/mmdbbench#788): a release from PyPI, never a branch. Moving to a later release is a change of `HUMEMDB_VERSION` in humemdb.env, which this module and the lane scripts read."""

import json
import os
import re
import sys

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "humemdb.env"), encoding="utf-8") as _fh:
    VERSION = re.search(r"^HUMEMDB_VERSION=(\S+)$", _fh.read(), re.M)[1]  # the one setting
REQUIREMENT = f"humemdb=={VERSION}"
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "humemdb.env"), encoding="utf-8") as _fh:
    SNB_VERSION = re.search(r"^HUMEMDB_SNB_VERSION=(\S+)$", _fh.read(), re.M)[
        1
    ]  # the LDBC SNB graph suites only (#1301)
SNB_REQUIREMENT = f"humemdb=={SNB_VERSION}"


def graph_version(suite, data_root):
    """The HumemDB release of a graph-lane command: the SNB one when GL_SUITE or the data root's manifest (`inputs.json`) names an SNB suite."""
    if not suite and data_root:
        try:
            with open(os.path.join(data_root, "inputs.json"), encoding="utf-8") as fh:
                suite = json.load(fh)["generator"].get("suite")
        except (OSError, TypeError, KeyError, ValueError, AttributeError):
            suite = None
    return SNB_VERSION if suite in ("snb", "snb_bi") else VERSION


if __name__ == "__main__":  # `python humemdb_pin.py <suite or ""> <data root>`, for graph_lanes/run_ab.sh
    print(graph_version(*sys.argv[1:3]))
