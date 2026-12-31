"""The time limits of a step, in one place, equal for every database and every lane (humemai/mmdbbench#174, `docs/decisions.md`). Stdlib only, no import of the repository,
so that every engine file can read them.

Four numbers: a small load or cell has 1 hour, a large one 4 hours, and one query or request has 300 s at every size. A supervisor enforces them from outside the process
that does the work. Every database gets the same ones, and no client sends a failed request again."""

LOAD_CAP_S_BY_SIZE = {"small": 3600, "large": 14_400}  # one load with its index build
CELL_LIMIT_S_BY_SIZE = {"small": 3600, "large": 14_400}  # one whole query cell
QUERY_LIMIT_S = 300  # one query or request: also every server-side time limit and lock wait
# Qdrant's server ends a search after 60 s unless told otherwise (v1.21.0, DEFAULT_SEARCH_TIMEOUT): every Qdrant server the harness starts gets the query limit.
QDRANT_SERVER_ENV = {"QDRANT__STORAGE__PERFORMANCE__SEARCH_TIMEOUT_SEC": str(QUERY_LIMIT_S)}
# The same for the other servers whose own default ends a request first, or answers with a part (docs/decisions.md). Every start gets them.
# MongoDB ends a transaction after 60 s and waits 5 ms for a lock inside one.
MONGO_SERVER_ARGS = (
    *("--setParameter", f"transactionLifetimeLimitSeconds={QUERY_LIMIT_S}"),
    *("--setParameter", f"maxTransactionLockRequestTimeoutMillis={QUERY_LIMIT_S * 1000}"),
)
# ArcadeDB (every build, server and embedded) waits 5 s for a commit or explicit lock, 60 s for one while it builds an index, and 30 s in its query queue.
ARCADE_SETTINGS = {
    f"arcadedb.{name}": str(QUERY_LIMIT_S * 1000)
    for name in ("commitLockTimeout", "explicitLockTimeout", "queryQueueTimeout", "index.buildCommitLockTimeout")
}
ARCADE_OPTS = " ".join(f"-D{name}={value}" for name, value in ARCADE_SETTINGS.items())
# Elasticsearch answers with a part of the result when a shard fails: with this it fails the request.
ELASTIC_SERVER_ENV = {"search.default_allow_partial_results": "false"}
CLIENT_WAIT_S = 330  # a served client's wait for one reply: above QUERY_LIMIT_S, so that the limit fires first

# How long an adapter waits for one call of a load, such as an index build. It is longer than every limit above plus the time the supervisor needs to stop a run, so the
# supervisor always ends the step first, as `over cap`, and a wait inside an adapter never turns a slow load into an engine error (#1267).
STOP_S = 600
INDEX_WAIT_S = max(*LOAD_CAP_S_BY_SIZE.values(), *CELL_LIMIT_S_BY_SIZE.values()) + STOP_S


def humemdb_lock_wait(cx):
    """Give a HumemDB connection the lock wait of every other SQLite-family engine (the library's own default is 5 s), and return it."""
    cx.execute(f"PRAGMA busy_timeout={QUERY_LIMIT_S * 1000}").fetchall()
    return cx
