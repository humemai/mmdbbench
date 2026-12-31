"""The time limits of a step, in one place, equal for every database and every lane (humemai/mmdbbench#174, `docs/decisions.md`). Stdlib only, no import of the repository,
so that every engine file can read them.

Four numbers: a small load or cell has 1 hour, a large one 4 hours, and one query has 300 s at every size (`table_core.CAP_S`). A supervisor enforces them from outside the process
that does the work."""

LOAD_CAP_S_BY_SIZE = {"small": 3600, "large": 14_400}  # one load with its index build
CELL_LIMIT_S_BY_SIZE = {"small": 3600, "large": 14_400}  # one whole query cell

# How long an adapter waits for one call of a load, such as an index build. It is longer than every limit above plus the time the supervisor needs to stop a run, so the
# supervisor always ends the step first, as `over cap`, and a wait inside an adapter never turns a slow load into an engine error (#1267).
STOP_S = 600
INDEX_WAIT_S = max(*LOAD_CAP_S_BY_SIZE.values(), *CELL_LIMIT_S_BY_SIZE.values()) + STOP_S
