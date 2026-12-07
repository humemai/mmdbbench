"""gen.py: the one shape and the probes of the cold-start study (ArcadeData/arcadedb-python#313), shared by tmpl.py (builds the template database)
and cell.py (checks every answer). No imports beyond the standard library. SCALE (1 in a timed run; 50 in the rehearsal; 100 in a dry run) divides the size."""
import os
import random

SCALE = max(1, int(os.environ.get("SCALE", "1")))
N = max(1000, 100_000 // SCALE)          # 100k documents D(k UNIQUE INTEGER, v = 7k, s = "row-k")
NQ = 120                                 # the number of queries of one process: the first, the 10th and the 20th are figures; 21 to 120 give the warm median
SQL = "SELECT FROM D WHERE k = ?"        # the same SQL text on every call, only the parameter changes
SEED = 20261207


def keys():
    """The NQ probe keys: the same list in every process of every arm (seeded), all inside [0, N)."""
    rng = random.Random(SEED)
    return [rng.randrange(N) for _ in range(NQ)]
