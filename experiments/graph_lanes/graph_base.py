"""What the engine classes of the graph lanes share: durability read-back, the analytics-option arm of the row, the counts and the default form of a cell."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p_ in (HERE, os.path.dirname(HERE)):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import bounded_class as bc  # noqa: E402

import graph_options as options  # noqa: E402


class GraphBase:
    """What the reference adapters share: the schema, the bulk load from the five files, the counts, and the SQL forms of every cell."""
    FORMS = {}                 # cell id -> [method names in the order tried]; default [`sql`]
    SCAN_CELLS = set()
    BULK_PATH = ""
    CANNOT = {}                # cell id -> reason, for an engine whose language cannot state a cell (design 3.5)
    DESIGN_ROW = None
    ANALYTICS_KEY = None       # the key of the engine's entry in `graph_options.OPTIONS`
    ARM = None

    def __init__(self, cpus="0-5", mem_gb=6, durability=bc.DEFAULT_CLASS, **kw):
        bc.check_class(durability)
        super().__init__(cpus, mem_gb, **kw)
        self.durability = durability

    def analytics_arm(self):
        return options.arm_row(self.ANALYTICS_KEY or self.name, self.ARM)

    def class_flag(self):
        return bc.flag_of(self.DESIGN_ROW)

    def durability_readback(self):
        return dict(self.settings(), class_flag=self.class_flag())

    def durability_fields(self):
        try:
            back = self.durability_readback()
        except Exception as e:      # noqa: BLE001
            back = {"error": f"{type(e).__name__}: {e}"[:200]}
        out = bc.row_fields(self.DESIGN_ROW, self.durability, back) if self.DESIGN_ROW else bc.not_in_design(self.name)
        out["durability_readback"] = back
        out["durability_class_engine"] = self.durability
        out["durability_flag"] = self.class_flag()
        return out

    def run_stats(self):
        return self.durability_fields()
