"""plan.py: what is specific to the result transport study (PREREG.md): units, grid, sizes, templates. study.py, cell.py and score.py import it."""
UNITS = ("narrow", "wide", "vec128", "vec768")
SHAPE_OF = {u: u for u in UNITS}
NIGHTS = {"main": 2, "rest": 2}
LABELS = ("1k", "100k", "1M")
NOMINAL = (1000, 100_000, 1_000_000)
GATE_LABELS = ("100k", "1M")
VALUES = {"narrow": 4, "wide": 50, "vec128": 132, "vec768": 772}
ALL_PATHS = ("iter_get", "iter_dict", "iter_dicts", "list_rs", "to_list", "first", "count", "to_json_list", "iter_json_batches",
             "to_columns", "to_arrow", "to_dataframe", "to_polars", "to_list_rec", "iter_get_rec")
# main: the seven paths that ended WEAK in the first run of 2026-11-01; rest: the other eight
PATHS = {"main": ("first", "iter_json_batches", "to_arrow", "to_columns", "to_dataframe", "to_json_list", "to_polars"),
         "rest": ("iter_dicts", "to_list", "list_rs", "iter_dict", "count", "iter_get", "iter_get_rec", "to_list_rec"),
         "smoke": ALL_PATHS}
ROWDICT = ("iter_dict", "iter_dicts", "list_rs", "to_list", "to_list_rec", "to_json_list", "iter_json_batches")
COLUMNAR = ("to_columns", "to_arrow", "to_dataframe", "to_polars")
# vec768 runs these at 1k only: their projected JVM peak memory was above 12,000 MiB (the grid change of 2026-10-26, before any timed run)
RSS_CAPPED = ("iter_get_rec", "to_list_rec", "to_json_list", "iter_json_batches", "to_columns", "to_arrow", "to_dataframe", "to_polars")
SIZES = {"full": (1_000_000, "1000,100000,1000000"), "smoke": (20_000, "100,2000,20000"), "dry": (2_000, "100,500,2000")}
# first guess of one unit-round in seconds (the larger of the older runs), replaced by the measured time of the unit's last round
FIRST_GUESS_S = {"narrow": 240, "wide": 1300, "vec128": 600, "vec768": 180}
TEMPLATE_SCRIPT = "tmpl.py"


def allowed(width, path, nominal):
    """The grid: a value budget by the nominal row count, so that a list of Python dicts cannot exhaust the laptop."""
    v = nominal * VALUES[width]
    if width == "vec768" and path in RSS_CAPPED and nominal > 1000:
        return False
    return v <= 1.5e8 if path in ROWDICT else v <= 8e8 if path in COLUMNAR else True


def units(study):
    return UNITS


def reps(unit):
    return 1


def sidecars(unit, k):
    return []


def scale_env(scale):
    rows, counts = SIZES[scale]
    return {"RT_ROWS": str(rows), "RT_COUNTS": counts}


def cell_env(unit, study):
    return {"RT_PATHS": ",".join(PATHS[study])}


def template_aux(shape):
    return []
