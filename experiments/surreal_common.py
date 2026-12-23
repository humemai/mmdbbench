"""What the embedded SurrealDB actually is.

The Python SDK (`surrealdb` on PyPI) compiles a SurrealDB core into its
extension module; `db.version()` reports the SDK's own version, not that
core's. At the September 2026 pin the SDK is 2.0.0 (uploaded 2026-04-23) and
the core it carries is surrealdb-core 2.3.10 (released 2025-09-19), while the
served twin runs v3.2.4. Every embedded row stamped "surrealdb-embedded:2.0.0"
until 2026-09-13, which named the client library as the engine (BUGS F39).

The core version is read from the compiled extension's bytes (the crate
records its own name and version there), so it follows the installed wheel
and is never typed.
"""

from __future__ import annotations

import json
import os
import re
from functools import lru_cache
from pathlib import Path

_CORE = re.compile(rb"surrealdb-core-(\d+\.\d+\.\d+)")


@lru_cache(maxsize=1)
def core_version() -> str | None:
    try:
        import surrealdb
    except ImportError:
        return None
    pkg = Path(surrealdb.__file__).parent
    for so in sorted(pkg.rglob("*.so")) + sorted(pkg.rglob("*.pyd")):
        m = _CORE.search(so.read_bytes())
        if m:
            return m.group(1).decode()
    return None


def sync_readback(log: str):
    """(sync mode, flush interval in ms) of the LAST start in a served SurrealDB's startup log, as the line prints them.

    3.x printed `Sync mode: background syncing on interval` and, on its own line, `Background write-ahead-log flushing: enabled (interval=1000ms)`.
    4.x prints the interval inside the mode line, `Sync mode: background syncing on interval (1000ms)`, and `Sync mode: never (handled by the OS)`.
    The mode returned has the parenthesis removed, so both read the same: `background syncing on interval`, `never`, `every transaction commit`."""
    modes = re.findall(r"Sync mode: ([^\r\n]+)", log)
    mode = interval = None
    if modes:
        mode = re.sub(r"\s*\(.*\)\s*$", "", modes[-1]).strip()
        m = re.search(r"\((\d+)ms\)\s*$", modes[-1].strip())
        interval = int(m.group(1)) if m else None
    last = list(re.finditer(r"Sync mode: ", log))
    ints = re.findall(
        r"Background write-ahead-log flushing: enabled \(interval=(\d+)ms\)", log[last[-1].start() :] if last else log
    )  # the last start only
    if ints and interval is None:  # the 3.x wording; a 4.x mode line carries its own interval
        interval = int(ints[-1])
    return mode, interval


def unnull(v):
    """The value with every SurrealQL `NULL` the 3.x client reads as `Null` turned into Python `None`.

    The 3.x client keeps NULL (the field is there, holding nothing) apart from NONE (no field): it reads NULL as the `Null` singleton, which is not equal to `None`. The lanes compare answers
    under the rule that an absent field equals a null one (design, comparison rule), so an answer goes through this before it is compared.
    """
    if type(v).__name__ in (
        "Null",
        "NullType",
    ):  # the client's singleton, matched by name so the tests of the lanes run without the client package
        return None
    if isinstance(v, dict):
        return {k: unnull(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [unnull(x) for x in v]
    return v


def with_null(v):
    """The value with every Python `None` turned into `Null`, so a document is stored with the null fields it was published with.

    The 3.x client sends `None` as NONE, which removes the field; a published null is a field that holds null, and "no field dropped" (design 3.2) needs it kept.
    """
    try:
        from surrealdb import Null
    except ImportError:  # no client package: nothing is sent, the tests of the lanes only look at the statement
        return v
    if v is None:
        return Null
    if isinstance(v, dict):
        return {k: with_null(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [with_null(x) for x in v]
    return v


def sdk_version(db=None) -> str | None:
    if db is not None:
        try:
            return str(db.version()).replace("surrealdb-", "")
        except Exception:  # noqa: BLE001
            pass
    try:
        from importlib.metadata import version

        return version("surrealdb")
    except Exception:  # noqa: BLE001
        return None


def engine_stamp(db=None) -> str:
    """ "surrealdb-embedded:<core> (sdk <sdk>)": the engine first, the client
    library that carries it second, in the shape the exporter reads."""
    core, sdk = core_version(), sdk_version(db)
    if core:
        return f"surrealdb-embedded:{core} (sdk {sdk or '?'})"
    return f"surrealdb-embedded:{sdk or '?'}"


# The `sync` option of the SurrealKV store path (core 4.0.0, measured by `strace`: 200 single-row commits took 212 `fdatasync` calls with no option or `sync=every`, and 25 calls in all with `sync=1s`
# or `sync=never`; the environment variable `SURREAL_SYNC_DATA` of the 2.3.10 core has no effect on 4.0.0). The same option and the same words as the served arm's RocksDB path.
SYNC_OPTION = {"bounded": "1s", "strict": "every"}


def with_sync(url: str, cls: str | None = None) -> str:
    """The store URL with the class's `sync` option, the one place the embedded class is set (it is part of the path, so it is fixed when the store opens)."""
    import bench_common

    cls = cls or bench_common.DURABILITY_CLASS
    cls = (
        "bounded" if cls == "relaxed" else cls
    )  # the default class of a run is `relaxed`; the embedded store has two settings, and the relaxed one is the `bounded` flush interval
    return f"{url}{'&' if '?' in url else '?'}sync={SYNC_OPTION[cls]}"


def sync_of(url: str) -> str | None:
    """The `sync` option of a store URL (the read-back of the embedded class: the engine has no SurrealQL read-back for it)."""
    import re

    m = re.search(r"[?&]sync=([^&]+)", url or "")
    return m.group(1) if m else None


def _core_from_campaign_rows(sdk: str) -> str | None:
    """The engine version a campaign row recorded beside this SDK version.

    `legacy_stamp_fixup` below resolves an old stamp by importing the pinned
    SDK wheel. On a host without that package -- the PUBLISH host is one --
    `core_version()` and `sdk_version()` both return None, the guard fails
    closed, and the stale stamp is returned unchanged. The September page
    published SurrealDB embedded as 2.0.0, the SDK, on four tables for exactly
    that reason (BUGS F63b), while the one lane stamped after 2026-09-13
    printed 2.3.10 beside it.

    The mapping does not need the wheel: the campaign's own rows carry it, in
    the rows that DO have the rich form. Same reasoning as
    `export_web._campaign_engine_string` -- one campaign, one pinned wheel, so
    a row recording "engine E (sdk S)" resolves every bare S in that file.
    Returns None rather than guessing when no row carries the pair.
    """
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "runs.jsonl")
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if "(sdk " not in line:
                    continue
                try:
                    ev = str(json.loads(line).get("engine_version") or "")
                except Exception:  # noqa: BLE001
                    continue
                m = re.fullmatch(r"surrealdb-embedded:(\d+\.\d+\.\d+) \(sdk (\d+\.\d+\.\d+)\)", ev)
                if m and m.group(2) == sdk:
                    return m.group(1)
    except OSError:
        return None
    return None


def legacy_stamp_fixup(engine_version: str) -> str:
    """Rows stamped before 2026-09-13 read "surrealdb-embedded:<sdk>". The core
    is a function of the pinned SDK wheel, so the same wheel resolves it --
    and where the wheel is not importable, the campaign's own rows do."""
    m = re.fullmatch(r"surrealdb-embedded:(\d+\.\d+\.\d+)", str(engine_version or ""))
    if not m:
        return engine_version
    if core_version() and m.group(1) == sdk_version():
        return engine_stamp()
    core = _core_from_campaign_rows(m.group(1))
    if core:
        return f"surrealdb-embedded:{core} (sdk {m.group(1)})"
    return engine_version


# ---------------------------------------------------------------------------
# SURVIVING A DROPPED WEBSOCKET (DECISIONS #91).
#
# Both served dense cells at the ten-million tier on mini built their index and
# then died inside the timed queries with "ConnectionClosedError: no close frame
# received or sent", at 5,007 s and about 4,700 s of a 28,800 s budget. Not a
# timeout, not an OOM kill, and the server container was up and healthy
# afterwards with nothing in its log after startup: the server survived and the
# client's socket went away.
#
# WHY IT GOES AWAY, read out of the SDK rather than guessed. The blocking
# WebSocket connection opens its socket lazily inside _send:
#
#     self.socket = ws_sync.connect(self.raw_url, max_size=None,
#                                   subprotocols=[websockets.Subprotocol("cbor")])
#
# Every other option is the websockets library's default, and two of those
# defaults decide this: ping_interval=20 and ping_timeout=20. The sync client
# runs a keepalive thread that pings every twenty seconds and CLOSES THE
# CONNECTION when no pong arrives within twenty more. A query that keeps the
# server busy for minutes is exactly the case where a pong does not come back
# in time, so the client hangs up on a server that is still working. That is a
# client-side default, not an engine limit, and it is set explicitly here
# instead of being inherited.
#
# The treatment is MongoDB's after a primary election, one file over in
# l1_tpc.py: when the connection is gone, build a new one, re-authenticate,
# re-select the namespace and database, and let the call through again once.
# The difference is that a reconnect must not be free: the retried call ran on
# a new socket after an unknown pause, so its LATENCY IS DISCARDED (see
# sample_kept below) and the row records how many reconnects happened.
WS_OPTIONS = {"ping_interval": None, "open_timeout": 60}
WS_OPTIONS_NOTE = (
    "websockets client keepalive disabled (ping_interval=None, "
    "open_timeout=60): its 20 s ping and 20 s pong deadline "
    "close the socket on a server that is busy answering "
    "(DECISIONS #91)"
)


def _apply_ws_options():
    """Set the socket options the SDK leaves at the library's defaults.

    The SDK takes no keyword for them and reaches the library through a module
    attribute, so the patch goes on that attribute. It is process-wide, which
    is safe here for one reason worth stating: the only WebSocket client in a
    cell IS this SDK.
    """
    try:
        import surrealdb.connections.blocking_ws as bws
    except Exception:  # noqa: BLE001 - embedded-only images have no ws module
        return False
    if getattr(bws.ws_sync.connect, "_bench_patched", False):
        return True
    _orig = bws.ws_sync.connect

    def connect(*a, **kw):
        for k, v in WS_OPTIONS.items():
            kw.setdefault(k, v)
        return _orig(*a, **kw)

    connect._bench_patched = True
    bws.ws_sync.connect = connect
    return True


# The exception the SDK raises when the socket is gone comes from the
# websockets library and from the standard library underneath it, and the SDK
# wraps some of them in its own types, so this matches on the NAME and the
# TEXT rather than on a class. Matching a class we import would miss exactly
# the case that produced this: a wrapped ConnectionClosedError.
_DROPPED_MARKS = (
    "connectionclosed",
    "no close frame",
    "connection closed",
    "websocketexception",
    "connectionreset",
    "broken pipe",
    "not connected",
    "socket is closed",
    "eof occurred",
)


def is_dropped_connection(exc) -> bool:
    text = f"{exc.__class__.__name__}: {exc}".lower()
    return any(m in text for m in _DROPPED_MARKS)


class _RetryingBuilder:
    """A query builder of the 3.x client whose `.execute()` rebuilds the call
    on a fresh connection once when the socket is dropped (the drop surfaces at
    `.execute()`, because the builder sends nothing before it)."""

    def __init__(self, owner, name, args, kwargs):
        self._owner, self._name, self._args, self._kwargs = owner, name, args, kwargs

    def execute(self):
        o = self._owner
        try:
            return getattr(o._c, self._name)(*self._args, **self._kwargs).execute()
        except Exception as e:  # noqa: BLE001
            if not is_dropped_connection(e):
                raise
            o.reconnect()
            return getattr(o._c, self._name)(*self._args, **self._kwargs).execute()


class ReconnectingClient:
    """A SurrealDB server connection that rebuilds itself when the socket dies.

    Wraps the SDK client rather than subclassing it: the SDK returns one of
    three connection classes from Surreal(url) depending on the scheme, so
    there is no single base to inherit from.
    """

    def __init__(self, open_fn):
        self._open_fn = open_fn
        self.reconnects = 0
        self.last_reconnect_error = None
        # Bumped on every reconnect. sample_kept() reads it to decide whether
        # the sample just timed ran on an unbroken connection.
        self.reconnect_epoch = 0
        # the reply wait of a running verify_timeout() scope, and the SDK scope that carries it on the
        # replacement connection after a reconnect (None outside a scope)
        self._verify_s = None
        self._verify_cms = []
        self._unsubscribe = None
        # the sample baseline, set before the watcher can fire: an SDK reconnect during the FIRST timed
        # query must discard that sample (sample_kept would otherwise adopt the moved epoch as baseline)
        _SAMPLE_EPOCHS[id(self)] = 0
        self._c = open_fn()
        self._watch_sdk_reconnect()

    def _watch_sdk_reconnect(self):
        """Count the SDK's own reconnects (issue #566).

        SDK 3.0.0 websocket connections reconnect by themselves when the socket
        drops (`reconnect=True` is the default) and publish the `"reconnecting"`
        event (`db.subscribe(event, listener)`, surrealdb/connections/events.py)
        when they start. That event is the signal: it advances `reconnects` and
        `reconnect_epoch` exactly like the harness's own reconnect, so
        `sample_kept()` drops the sample that paid for it. A drop noticed while
        idle advances the epoch between samples and costs the next sample,
        which is the conservative direction `sample_kept` documents. A query
        that fails on a dropped socket after the SDK gave up is still retried
        and counted by `reconnect()`. Clients without `subscribe` (a fake, an
        embedded connection) are not watched.
        """
        if self._unsubscribe is not None:
            try:
                self._unsubscribe()
            except Exception:  # noqa: BLE001
                pass
            self._unsubscribe = None
        sub = getattr(self._c, "subscribe", None)
        if not callable(sub):
            return

        def _on_sdk_reconnecting(*_a):
            self.reconnects += 1
            self.reconnect_epoch += 1
            self.last_reconnect_error = "SDK reconnect (connection dropped)"

        try:
            self._unsubscribe = sub("reconnecting", _on_sdk_reconnecting)
        except Exception:  # noqa: BLE001
            self._unsubscribe = None

    def _end_verify(self):
        cms, self._verify_cms, self._verify_s = self._verify_cms, [], None
        for cm in reversed(cms):
            cm.__exit__(None, None, None)

    # Reconnecting to close is a reconnect that exists only to be thrown away,
    # and it would count itself on the row. A close that fails because the
    # socket is already gone has done its job.
    NO_RETRY = {"close"}
    # the SDK methods that return a builder; the others run when called
    BUILDERS = {"query", "select", "delete"}

    def __getattr__(self, name):
        attr = getattr(self._c, name)
        if not callable(attr):
            return attr
        if name in self.NO_RETRY:
            return attr

        if name in self.BUILDERS:
            # the 3.x client sends nothing until `.execute()`, so the socket
            # can only be found dead there: the retry wraps the execute
            return lambda *a, **kw: _RetryingBuilder(self, name, a, kw)

        def call(*a, **kw):
            try:
                return attr(*a, **kw)
            except Exception as e:  # noqa: BLE001
                if not is_dropped_connection(e):
                    raise
                self.reconnect()
                # ONCE. A second drop on a fresh connection is not a dropped
                # socket any more, it is a server that cannot answer, and the
                # cell should fail with that rather than retry forever.
                return getattr(self._c, name)(*a, **kw)

        return call

    # How long to keep trying to get the connection back. A socket that dropped
    # because the server bounced cannot be reopened in the same millisecond,
    # and a reconnect that gives up instantly would turn every recoverable
    # drop into a dead cell -- which is the outcome this whole path exists to
    # avoid. Bounded, because a server that is gone for a minute is a failure
    # and the cell should say so rather than sit there.
    RECONNECT_WINDOW_S = 60
    RECONNECT_SLEEP_S = 1.0

    def reconnect(self):
        import time as _time

        try:
            self._c.close()
        except Exception:  # noqa: BLE001
            pass
        deadline = _time.monotonic() + self.RECONNECT_WINDOW_S
        last = None
        while True:
            try:
                self._c = self._open_fn()
                self._watch_sdk_reconnect()
                break
            except Exception as e:  # noqa: BLE001
                last = e
                if _time.monotonic() >= deadline:
                    raise
                _time.sleep(self.RECONNECT_SLEEP_S)
        if self._verify_s is not None and callable(getattr(self._c, "timeout", None)):
            cm = self._c.timeout(self._verify_s)
            cm.__enter__()
            self._verify_cms.append(cm)
        self.reconnects += 1
        self.reconnect_epoch += 1
        self.last_reconnect_error = None if last is None else f"{last.__class__.__name__}: {last}"
        return self.reconnects


def query_memory_env(mem_gb):
    """The environment of a served SurrealDB that gives its queries half of the cell's memory budget (`mem_gb`, the cap every engine gets).

    From 4.0.0 all queries of a server together may hold `SURREAL_MEMORY_LIMIT` in sorts, groups and joins before they spill to disk, and a query whose values
    cannot spill fails above it ("The query was not executed due to the memory threshold being reached"). The server reads the container's limit for its block
    cache but not for this one: unset, it is 2 GiB whatever the container has (https://surrealdb.com/docs/surrealdb/cli/env). Half is the vendor's own ratio
    of this limit to the memory threshold. The embedded package does not read this variable: see `set_embedded_query_memory`.
    """
    return {"SURREAL_MEMORY_LIMIT": f"{int(mem_gb * 1024) // 2}MiB"}


def query_memory_args(mem_gb):
    """`query_memory_env` as `docker run` arguments."""
    return [x for k, v in query_memory_env(mem_gb).items() for x in ("-e", f"{k}={v}")]


def set_embedded_query_memory(mem_gb):
    """Give the embedded SurrealDB of this process the query memory of the served one: half of the cell's memory budget (`mem_gb`). Call it before the store opens.

    The embedded package (`surrealdb[embedded]` 3.0.0, core 4.0.0) builds its datastore with an empty configuration, so `SURREAL_MEMORY_LIMIT` never reaches it and its
    queries have the core's default of 2 GiB. The core reads one memory variable from the process environment itself, `SURREAL_MEMORY_THRESHOLD`, and with no
    `memory_limit` set takes half of it as the limit. So the threshold is the whole budget. The same threshold would also refuse queries once the process passes it, in a
    build that tracks allocations; this package does not, so only the limit applies. The core reads the variable once, at its first use in a process.
    """
    import os

    os.environ["SURREAL_MEMORY_THRESHOLD"] = f"{int(mem_gb * 1024)}MiB"


def served_durability():
    """The served arm's durability string at this cell's class (BUGS F165).

    The server's mode is set on its storage path by the runner (sync=never,
    or sync=every in the strict class) and read back from its startup log
    before the client starts, so a cell that reaches here runs the mode this
    string names. Every served adapter sets it in its open, beside the client.
    """
    import bench_common

    return bench_common.at_class(bench_common.DURABILITY_SURREAL_SERVER)


SETUP_TIMEOUT_S = (
    30  # the SDK's own default wait, kept for sign-in and namespace selection (a measured query waits REPLY_TIMEOUT_S)
)


def _setup_wait(c):
    """The 30 s scope of session setup on a connection built with the long reply wait; a client without `timeout()` gets a no-op."""
    import contextlib

    if callable(getattr(c, "timeout", None)):
        return c.timeout(SETUP_TIMEOUT_S)
    return contextlib.nullcontext()


def served_client(url=None, ns="bench", db="bench", user="root", password="root", reply_timeout_s=None):
    """The served SurrealDB connection every lane opens, with #91's treatment.

    One function rather than four copies of the same four lines, so a lane
    cannot end up with the reconnect path and another without it.

    `reply_timeout_s` is the SDK's wait for each reply (`Surreal(url, timeout=...)`); None keeps the SDK's 30 s. Sign-in and namespace selection always wait SETUP_TIMEOUT_S.
    The lanes that have a cap per query execution pass REPLY_TIMEOUT_S (#726), so the cap fires before the client gives up.
    """
    import os

    _apply_ws_options()

    def _open():
        from surrealdb import Surreal

        host = os.environ.get("BENCH_SERVER_HOST", "localhost")
        c = Surreal(url or f"ws://{host}:8000/rpc", **({} if reply_timeout_s is None else {"timeout": reply_timeout_s}))
        # session setup keeps the SDK's old 30 s: a stalled sign-in must not outlast the lane's startup deadline and the reconnect window
        with _setup_wait(c):
            c.signin({"username": user, "password": password})
            c.use(ns, db)
        return c

    return ReconnectingClient(_open)


# The 3.x SDK waits 30 s for each reply (`timeout=30` on the connection). That is right for a
# measured query, which must fail loudly rather than hide a stall, and it is wrong for the one
# statement a load runs after its last batch to check that every record is there: on the mini
# (2026-12-12, document-lanes loadb) the count of a 1,000,000-record table after a 5,000 s load
# got no reply within 30 s and threw the whole load away. `SELECT count() ... GROUP ALL` is
# already the documented cheap count (a CountScan over record keys, see the DEFINE INDEX page,
# "Count index"), so the fix is not another query: it is a longer wait for this one call, through
# the SDK's own scoped override `db.timeout(seconds)`. Measured queries never go through here.
VERIFY_TIMEOUT_S = 900

# The lanes' measured queries have a cap per execution (300 s, `table_core.CAP_S`, PREREG section 6), and the SDK's 30 s ended
# them first: a graph query over 30 s came back as a TransportTimeoutError, not `over cap` (#726), and the server went on
# running it, so the next form and cell met a busy server. A measured query now waits for the cap, plus a margin that
# is longer than the grace the qualify parent gives the cap's own handler (`graph_cells.CAP_GRACE_S`, 5 s): the cap
# fires first, the row is `over cap`, and the qualify child is ended and its server container removed, so the next form
# runs on a fresh server. It is still a bound, so a stalled query fails loudly. The lanes pass it to `served_client`.
REPLY_TIMEOUT_S = 330


def verify_timeout(client, seconds=VERIFY_TIMEOUT_S):
    """A context manager that gives the verification call inside it `seconds` to be answered.

    A client without the SDK's `timeout()` (the embedded one has no socket to wait on) gets a
    no-op, so a caller does not need to know which arm it is on. The SDK keys the override to one
    connection, so a ReconnectingClient also remembers the wait and `reconnect()` applies it to the
    replacement connection before the retried call runs; the scope's exit ends it on both.
    """
    import contextlib

    @contextlib.contextmanager
    def scope():
        if not callable(getattr(client, "timeout", None)):
            yield
            return
        if isinstance(client, ReconnectingClient):
            client._verify_s = seconds
        with client.timeout(seconds):
            try:
                yield
            finally:
                # replacement connections' scopes end first, in reverse order of entry (the SDK resets a
                # shared ContextVar token on each exit), then the original's when this `with` closes
                if isinstance(client, ReconnectingClient):
                    client._end_verify()

    return scope()


_SAMPLE_EPOCHS = {}


def _counter(client, name):
    """The int a ReconnectingClient keeps under `name`, or None.

    NOT `getattr(client, name, None)`, AND THE DIFFERENCE KILLED EVERY MONGODB
    CELL IN THE TPC LANE (2026-09-14, found at SF1). A pymongo `Database`
    answers ANY attribute name by returning a `Collection` of that name, so
    `getattr(db, "reconnects", None)` is not None, it is
    `Collection(bench.reconnects)`. `stamp_reconnects` then wrote that object
    onto the row and the cell died four and a half minutes in, at the final
    `json.dump`, with "Object of type Collection is not JSON serializable" --
    after the load, after every query, having produced nothing. The same
    duck-typing made `sample_kept` compare two freshly minted Collections on
    every timed sample; pymongo's `__eq__` happened to call them equal, so it
    returned True by luck rather than by design.

    The skeleton sweep did not catch it because DECISIONS #91 landed mid-sweep
    and the l1tpc MongoDB cells had already run. It is not scale-dependent: SF1
    is simply the first size at which those cells were run again.

    A reconnect counter is an int. Anything else is an adapter answering a
    question it was not asked, and the right reading of it is "this adapter has
    no reconnect counter".
    """
    v = getattr(client, name, None)
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def sample_kept(adapter) -> bool:
    """Did the sample just timed run on a connection that never dropped?

    False exactly once per reconnect, for the call that hit the dead socket:
    that call paid for a fresh connection and a re-authentication, so its
    latency is the reconnect's, not the query's, and #91 says it is not
    counted. Every other call, and every adapter that is not a reconnecting
    SurrealDB client, returns True and nothing changes.

    Conservative in one direction on purpose: if a connection drops during
    UNTIMED work (a build, a schema statement), the next timed sample is the
    one discarded. One sample out of a thousand is the cheaper error.
    """
    client = getattr(adapter, "db", None)
    epoch = _counter(client, "reconnect_epoch")
    if epoch is None:
        return True
    key = id(client)
    was = _SAMPLE_EPOCHS.get(key, epoch)
    _SAMPLE_EPOCHS[key] = epoch
    return epoch == was


def keep(adapter, samples, value):
    """Append a timed sample unless the connection broke while it was taken."""
    if sample_kept(adapter):
        samples.append(value)


def stamp_reconnects(out, adapter):
    """`reconnects` on every SurrealDB row, zero when nothing happened.

    A number on the row rather than an exception in a log: the ten-million
    failures were only ever visible as a traceback, so nothing downstream could
    see them and no gate could refuse a cell that had silently lost its server
    and come back.
    """
    client = getattr(adapter, "db", None)
    n = _counter(client, "reconnects")
    if n is not None:
        out["reconnects"] = n
        out["surreal_ws_options"] = WS_OPTIONS_NOTE
        return n
    # The embedded arm has no socket to lose, and it still records the field,
    # at zero: a column that exists only on the rows that failed is a column
    # nobody reads until it is too late.
    if "surreal" in str(getattr(adapter, "name", "")).lower():
        out["reconnects"] = 0
        out["surreal_ws_options"] = "in-process: no connection to drop"
        return 0
    return None


# THE SERVER BUILDS ITS HNSW INDEX IN THE BACKGROUND (BUGS F134, DECISIONS
# #117). On the 3.2.4 server an HNSW index defined before a bulk load is filled
# asynchronously: the insert returns long before the index holds the rows, and
# INFO FOR INDEX says `ready` throughout (it also says `ready` four seconds
# into a `DEFINE ... CONCURRENTLY` over 50k rows whose queries still take six
# seconds). Until the index catches up, each KNN query also brute-forces the
# rows it has not indexed yet, so its latency stays in seconds while that
# backlog lasts and drops to milliseconds once it is gone (laptop, pinned
# image, 50k x 64: 6.1, 7.8, 8.9 s, then 5.8 ms after 282 s). Defining the index AFTER the load avoids the
# background build but runs it as one RocksDB transaction, which failed with
# "Transaction conflict ... MemTable" in the lane at 50k and cannot be relied
# on at 500k or 1M.
#
# So the served arms keep the engine's own order (index first, then the load)
# and wait here, INSIDE the timed build, until the index has caught up: the
# build then counts the index work and the first timed query meets a finished
# index. The signal is the only one the server gives: a one-neighbour KNN probe
# whose latency has stopped falling. Probes are spaced ten times their own
# duration (at least SETTLE_MIN_GAP_S), so while a backlog drains the latency
# keeps falling between probes, and the probes cost the build at most a tenth
# of the wall time. Two conditions, because either alone can be fooled:
#   FLAT: the last SETTLE_WINDOW probes sit within max(50%, 25 ms) of their
#     minimum (an absolute floor, because a settled 10 ms query jitters by
#     tens of percent);
#   DRAINED: the latest probe is at most a twentieth of the first one, or the first
#     one was already fast (under SETTLE_FAST_MS), meaning there was no
#     backlog. A large backlog draining slowly can look flat for a window; it
#     cannot also have fallen to a twentieth of where it started (a probe's
#     brute-force share is proportional to the backlog, so a twentieth means
#     at most 5% of the rows are still unindexed, and a window of four flat
#     probes cannot fit inside the last 5% of a drain that falls by a sixth
#     between probes).
SETTLE_WINDOW = 4
SETTLE_REL_BAND = 0.5
SETTLE_ABS_BAND_MS = 25.0
SETTLE_DRAINED = 0.05
SETTLE_FAST_MS = 500.0
SETTLE_MIN_GAP_S = 10.0
SETTLE_GAP_FACTOR = 10.0
# With no backlog (the first probe already fast) the window only confirms, and
# ten-second gaps would add half a minute of our own waiting to the engine's
# build time; the confirmations are then taken half a second apart.
SETTLE_FAST_GAP_S = 0.5


def await_hnsw_settled(db, table, field, dim, deadline_s=None, sleep=None, log=None):
    """Block until a KNN probe on `table.field` answers at steady latency.

    Returns the evidence for the row: seconds waited, probes taken, the first
    and last probe latency. Raises if `deadline_s` passes first, so a cell
    never times queries against an index that has not caught up.
    """
    import random as _random
    import time as _time

    sleep = sleep or _time.sleep
    rnd = _random.Random(20260926)
    vec = [rnd.gauss(0.0, 1.0) for _ in range(dim)]
    norm = sum(x * x for x in vec) ** 0.5 or 1.0
    vec = [x / norm for x in vec]
    sql = f"SELECT id FROM {table} WHERE {field} <|1,40|> $q"
    t0 = _time.perf_counter()
    lat = []
    while True:
        s = _time.perf_counter()
        db.query(sql, {"q": vec}).execute()
        ms = (_time.perf_counter() - s) * 1000.0
        lat.append(ms)
        if log:
            log(f"hnsw-settle probe={len(lat)} ms={ms:.1f} t={_time.perf_counter() - t0:.0f}s")
        win = lat[-SETTLE_WINDOW:]
        flat = len(win) == SETTLE_WINDOW and max(win) - min(win) <= max(SETTLE_REL_BAND * min(win), SETTLE_ABS_BAND_MS)
        drained = ms <= SETTLE_DRAINED * lat[0] or lat[0] < SETTLE_FAST_MS
        if flat and drained:
            return {
                "settle_s": round(_time.perf_counter() - t0, 2),
                "settle_probes": len(lat),
                "settle_first_ms": round(lat[0], 2),
                "settle_last_ms": round(ms, 2),
            }
        if deadline_s is not None and _time.perf_counter() - t0 > deadline_s:
            raise RuntimeError(
                f"HNSW index on {table}.{field} did not settle in {deadline_s:.0f}s (probe latencies ms: {[round(x) for x in lat[-6:]]})"
            )
        _floor = SETTLE_FAST_GAP_S if lat[0] < SETTLE_FAST_MS else SETTLE_MIN_GAP_S
        sleep(max(_floor, SETTLE_GAP_FACTOR * ms / 1000.0))
