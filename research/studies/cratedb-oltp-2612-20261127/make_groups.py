#!/usr/bin/env python3
"""make_groups.py: writes studies.json, groups-s.json, groups-m.json and images-arms.json of this kit, so the two plans cannot drift apart."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILD = "b1"
CELL = {"backend": "cratedb_tpc", "lane": "l1tpc", "scale": "tpch1", "mem_gb": 16, "workloads": ["oltp"]}
GROUP = {"title": "CrateDB 6.4.7, documents transaction cells (relaxed and strict)", "arms": ["cratedb_tpc"], "engine_version": "CrateDB 6.4.7",
         "server_image_ref": "crate@sha256:978bd9be5585eef8dc11d29043c858278ef25fb0ec3b160c2c18bea0da9115b8",   # the image of the b4 analytics rows
         "expect_labels": ["l1tpc/tpch1/cratedb_tpc/oltp", "l1tpc/tpch1/cratedb_tpc/oltp strict"], "cells": [CELL]}


def dump(name, obj):
    (HERE / name).write_text(json.dumps(obj, indent=1) + "\n", encoding="utf-8")


dump("studies.json", {"s": f"cmp-crateoltp-2612-s-20261127-{BUILD}", "m": f"cmp-crateoltp-2612-smoke-20261127-{BUILD}", "build": BUILD})
dump("groups-s.json", {"phase": "s", "kept": [], "groups": {"crateoltp": GROUP}})
dump("groups-m.json", {"phase": "m", "kept": [], "groups": {"crsmoke": GROUP}})
dump("images-arms.json", {"arms": ["cratedb_tpc"]})
print("wrote studies.json groups-s.json groups-m.json images-arms.json")
