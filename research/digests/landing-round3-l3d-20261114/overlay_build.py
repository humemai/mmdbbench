#!/usr/bin/env python3
"""overlay_build.py: build results/dense_mp5_<pin> and dense_mp5_small_<pin> of the landing copy from labelled sources with land_stage.apply_overlay_merge
(overlay_merge.merge: the same name with other bytes refuses, a lean file replaces a vendor-driver or wire file, MANIFEST.txt beside the files).

  overlay_build.py --exp-dir X --pin a3a5d1245 --overlay LABEL:PIN:DIR [--overlay ...] [--exclude ARM ...]
"""
import argparse, os, sys
from pathlib import Path
ap = argparse.ArgumentParser()
ap.add_argument("--exp-dir", required=True); ap.add_argument("--pin", required=True)
ap.add_argument("--overlay", action="append", default=[]); ap.add_argument("--exclude", action="append", default=[])
a = ap.parse_args()
os.environ.setdefault("BENCH_ENGINE_COMMIT", a.pin)
sys.path.insert(0, a.exp_dir)
import land_stage
land_stage.apply_overlay_merge(a.overlay, a.exclude, a.pin, results=Path(a.exp_dir) / "results")
