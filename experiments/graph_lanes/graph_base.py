"""What the engine classes of the graph lanes share: durability read-back, the analytics-option arm of the row, the counts and the default form of a cell."""

import contextlib
import itertools
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
for p_ in (HERE, os.path.join(os.path.dirname(HERE), "table_lanes"), os.path.dirname(HERE)):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import bounded_class as bc  # noqa: E402
import vendor_memory  # noqa: E402

import graph_options as options  # noqa: E402
import table_engines as tl  # noqa: E402


class GraphBase:
    """What the reference adapters share: the schema, the bulk load from the five files, the counts, and the SQL forms of every cell."""

    FORMS = {}  # cell id -> [method names in the order tried]; default [`sql`]
    SCAN_CELLS = set()
    BULK_PATH = ""
    CANNOT = {}  # cell id -> reason, for an engine whose language cannot state a cell (design 3.5)
    DESIGN_ROW = None
    ANALYTICS_KEY = None  # the key of the engine's entry in `graph_options.OPTIONS`
    ARM = None
    harness_s = (
        0.0  # seconds `batches` spent making rows: the harness's work, which an LSQB load takes out of its clock
    )

    def __init__(self, cpus="0-5", mem_gb=6, durability=bc.DEFAULT_CLASS, **kw):
        bc.check_class(durability)
        super().__init__(cpus, mem_gb, **kw)
        self.durability = durability

    @contextlib.contextmanager
    def harness(self):
        """Time of the harness's own work inside a load, counted into `harness_s`."""
        t0 = time.perf_counter()
        yield
        self.harness_s += time.perf_counter() - t0

    def batches(self, rows, size):
        """Lists of at most `size` items of any iterable, so that a load never needs a whole table in memory."""
        it = iter(rows)
        while True:
            t0 = time.perf_counter()
            part = list(itertools.islice(it, size))
            self.harness_s += time.perf_counter() - t0
            if not part:
                return
            yield part

    def analytics_arm(self):
        return options.arm_row(self.ANALYTICS_KEY or self.name, self.ARM)

    def class_flag(self):
        return bc.flag_of(self.DESIGN_ROW)

    def durability_readback(self):
        return dict(self.settings(), class_flag=self.class_flag())

    def durability_fields(self):
        try:
            back = self.durability_readback()
        except Exception as e:  # noqa: BLE001
            back = {"error": f"{type(e).__name__}: {e}"[:200]}
        out = bc.row_fields(self.DESIGN_ROW, self.durability, back) if self.DESIGN_ROW else bc.not_in_design(self.name)
        out["durability_readback"] = back
        out["durability_class_engine"] = self.durability
        out["durability_flag"] = self.class_flag()
        return out

    def analytics_stats(self):
        """What the engine reports about its analytics structure (build time, memory) for the row; none for an engine without one."""
        return {}

    def memory_floor_mb(self):
        """The smallest container memory (MiB) the engine's own memory settings need, or None: `vendor_memory.container_memory` never gives less (Neo4j states one)."""
        return None

    def container_memory(self, limit):
        return vendor_memory.container_memory(self, limit, int(self.mem_gb * 1024))

    def server_stats(self):
        """The server's figures (`tl.PostgresEngine.run_stats`): of a container of its own, its peak memory and whether the kernel ended it for memory (the
        calibration learns a served engine's limit from them, and a row without them is never used for it); of a server in the test's container, only an
        out-of-memory kill there."""
        served_here = getattr(self, "cname", None) or getattr(self, "server_in_scope", False)
        return tl.PostgresEngine.run_stats(self) if served_here else {}

    def run_stats(self):
        out = self.durability_fields()
        out.update(self.analytics_stats())
        if self.klass == "served":
            out.update(self.server_stats())
        return out
