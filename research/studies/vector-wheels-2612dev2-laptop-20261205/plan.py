"""plan.py: what is specific to the vector study (PREREG.md): units, shapes, reps, sizes. study.py, cell.py and score.py import it."""
ALL_UNITS = ("vec128", "vec768", "vec1536", "vec128m")
# study main: the three 100,000-vector units; study big: the 1,000,000 x 128-d unit (a round of it is longer than the other three together)
NIGHTS = {"main": 2, "big": 3}
UNITS_OF = {"smoke": ALL_UNITS, "main": ALL_UNITS[:3], "big": ALL_UNITS[3:]}
SHAPE_OF = {u: "v" for u in ALL_UNITS}          # one empty template database, copied for every run
SCALES = {"full": 1, "smoke": 50, "dry": 100}
GATING = ("build_s", "fn_def_p50_ms", "fn_safe_p50_ms", "sql_def_p50_ms", "sql_safe_p50_ms")
GATE = {u: GATING for u in ALL_UNITS}
MODES = ("fn_def", "fn_safe", "sql_def", "sql_safe")
# figures shown as a ratio native / JVM (time, memory: below 1 is better for native; rate: above 1 is better for native)
REPORTED = ("vec_load_s", "peak_rss_build_mib", "peak_rss_mib") + tuple(f"{m}_p99_ms" for m in MODES) + tuple(f"{m}_qps" for m in MODES)
NAME = {"vec128": "100,000 x 128-d (SIFT, Euclidean)", "vec768": "100,000 x 768-d (clustered, cosine)",
        "vec1536": "100,000 x 1536-d (clustered, cosine)", "vec128m": "1,000,000 x 128-d (SIFT, Euclidean)"}
# first guess of one unit-round in seconds (three arms; the full-shape seconds of the dry run of the study of 2026-10-26 plus gates),
# replaced by the measured time after the first round
FIRST_GUESS_S = {"vec128": 380, "vec768": 950, "vec1536": 1650, "vec128m": 5300}
TEMPLATE_SCRIPT = "tmpl.py"


def units(study):
    return UNITS_OF[study]


def reps(unit):
    return 1


def sidecars(unit, k):
    return []


def scale_env(scale):
    return {"SCALE": str(SCALES[scale])}


def cell_env(unit, study):
    return {}


def template_aux(shape):
    return ["data.json"]
