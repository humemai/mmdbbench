"""_imgfacts.py (2026-11-01): size and image-generation time of the images the timed run USED (img/<arm>/info.txt, the sha256 that ab/arms.txt
names), for the issue generators. ab-score.md's 'Images' table is from the old pin's stage-1 builds and is stale; never read sizes from it."""
import os, re

IMG = os.path.expanduser("~/build-scratch/native-opt-ab-e353330c5c/img")
H = os.path.dirname(os.path.abspath(__file__))


def facts(arm):
    t = open(os.path.join(IMG, arm, "info.txt")).read()
    size = int(re.search(r"size_bytes=(\d+)", t).group(1)); sha = re.search(r"sha256=([0-9a-f]{64})", t).group(1)
    arms = open(os.path.join(H, "ab", "arms.txt")).read()
    if not re.search(rf"^\s+{arm}\s.*{sha}\s*$", arms, re.M):
        raise SystemExit(f"_imgfacts: arm {arm}'s info.txt sha256 is not the one ab/arms.txt names")
    m = re.search(r"image_generation=(\d+)m (\d+)s", t)
    gen = int(m.group(1)) * 60 + int(m.group(2)) if m else None
    return {"size": size, "mib": size / 1048576, "gen_s": gen, "gen": f"{m.group(1)} min {m.group(2)} s" if m else None}
