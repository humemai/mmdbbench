"""plan.py: what is specific to the reopen study (PREREG.md): units, shapes, reps, sidecars, sizes. study.py, cell.py and score.py import it."""
import os

UNITS = ("d4", "d4w")  # study c3: d1, d2 and d3 are not run (they were read in run c2)
SHAPE_OF = {"d1": "d1", "d2": "d2", "d3": "d3", "d4": "d4", "d4w": "d4"}
NIGHTS = {"main": 3}
SCALES = {"full": 1, "smoke": 50, "dry": 100}
GATE = {"d1": ("open_s", "first_query_s", "peak_rss_mib"), "d2": ("open_s", "first_query_s", "peak_rss_mib"),
        "d3": ("open_s", "first_query_s", "peak_rss_mib"), "d4": ("open_s", "first_query_s", "peak_rss_mib"),
        "d4w": ("open_s", "warm_up_s", "first_query_s", "peak_rss_mib")}
NAME = {"d1": "D1 100,000 documents, unique index", "d2": "D2 1,000,000 documents, unique and non-unique index",
        "d3": "D3 graph of 100,000 vertices and 500,000 edges (first 2-hop)", "d4": "D4 100,000 x 768-d vectors (first find_nearest)",
        "d4w": "D4 with warm_up() before the first find_nearest"}
# first guess of one unit-round in seconds (from the estimate of the study of 2026-10-26), replaced by the measured time
FIRST_GUESS_S = {"d1": 240, "d2": 400, "d3": 360, "d4": 900, "d4w": 800}
TEMPLATE_SCRIPT = "tmpl.py"


def units(study):
    return UNITS


def reps(unit):
    return 3


def sidecars(unit, k):
    """The untimed heap sweep: d4 on both wheels at each explicit maximum heap, in each of the first KIT_SIDE rounds."""
    if unit != "d4" or k >= int(os.environ["KIT_SIDE"]):
        return []
    return [(f"heap.{arm}.{heap}.{k}", arm, heap) for arm in "BA" for heap in os.environ["KIT_SWEEP_HEAPS"].split()]


def scale_env(scale):
    return {"SCALE": str(SCALES[scale])}


def cell_env(unit, study):
    return {}


def template_aux(shape):
    return ["d4.queries.json"] if shape == "d4" else []
