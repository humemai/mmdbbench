"""plan.py: what is specific to the load study (PREREG.md): units, arms, sizes. study.py, scorelib.py, cell.py and score.py import it."""
import os

# a unit is one wheel and one shape: j = JVM wheel (arcadedb-jvm), n = native wheel (arcadedb); docs = documents, graph = vertices and edges
UNITS = ("jdocs", "jgraph", "ndocs", "ngraph")
SHAPE_OF = {u: "empty" for u in UNITS}  # one empty template database: the schema and the load are made inside every process
NIGHTS = {"main": 2}
SCALES = {"full": 1, "smoke": 50, "dry": 100}
# arm A is the wrapper, Z is A again (the A/A control), the others are the statement forms the rule asks about
KIND = {"docs": {"A": "wrapper", "Z": "wrapper", "B": "sql", "C": "loop", "D": "cypher", "E": "sqljson"},
        "graph": {"A": "wrapper", "Z": "wrapper", "B": "sql", "C": "cypher"}}
ARMS = {"docs": "ABCDEZ", "graph": "ABCZ"}
NAME = {"docs": {"A": "insert_many", "B": "INSERT ... CONTENT :rows (list parameter)", "C": "one INSERT ... SET per row",
                 "D": "openCypher UNWIND ... CREATE", "E": "INSERT ... CONTENT as JSON text"},
        "graph": {"A": "graph_batch", "B": "SQL CREATE EDGE per edge", "C": "openCypher UNWIND ... MATCH ... CREATE"}}
# first guess of one unit-round in seconds (the model of the study of 2026-10-26: 413, 163, 205, 86), replaced by the measured time
FIRST_GUESS_S = {"jdocs": 700, "jgraph": 350, "ndocs": 450, "ngraph": 250}
TEMPLATE_SCRIPT = "tmpl.py"


def shape(unit):
    return unit[1:]


def wheel_of(unit, arm):
    return "jvm" if unit[0] == "j" else "native"


def arms(unit):
    return ARMS[shape(unit)]


def units(study):
    return UNITS


def reps(unit):
    return 1


def sidecars(unit, k):
    return []


def scale_env(scale):
    return {"SCALE": str(SCALES[scale])}


def cell_env(unit, study):
    return {}


def template_aux(shape_name):
    return []


def sizes():
    """(documents, vertices, edges, lookups) at the scale of this process; 1,000,000 / 200,000 / 500,000 / 2,000 in a timed run."""
    s = max(1, int(os.environ.get("SCALE", "1")))
    return max(1000, 1_000_000 // s), max(1000, 200_000 // s), max(2000, 500_000 // s), 2000 if s == 1 else 300
