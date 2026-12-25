"""The one HumemDB version every lane's HumemDB class runs (humemai/mmdbbench#788): a release from PyPI, never a branch. Moving to a later release is a change of `VERSION` here and nothing else."""

import os
import re

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "humemdb.env"), encoding="utf-8") as _fh:
    VERSION = re.search(r"^HUMEMDB_VERSION=(\S+)$", _fh.read(), re.M)[1]  # the one setting
REQUIREMENT = f"humemdb=={VERSION}"
