"""The five TPC-C transactions as cells of the table OLTP lane (humemai/mmdbbench#993), on the data of tpcc_data.py. Written from the TPC-C specification 5.11.0.

Ours, not TPC-certified. There are no keying or think times (Clause 5.2.5) and no terminals, so no figure here is comparable to TPC Benchmark Results (`NOTE`).

The parameters of every transaction are made ahead from a seed (`stream`), so every database runs the same transactions; `STREAM_SHA256` publishes their checksums.
The transactions (`TpccSession`) are logical steps with one SQL text per statement. What a database gives is the lane's own engine interface (`client_connect` or
`client_thread_copy` to open a session, `begin`, `commit`, `rollback`, `fetch`, `exec`, `is_conflict`), and what differs between SQL dialects is in `Dialect`. The engines
that take no SQL (MongoDB, ArangoDB, SurrealDB) run the same steps over documents (`table_tpcc_docs.py`).
A transaction the database refuses because another one was writing is sent again, at most `MAX_TRIES` times, and both the retries and the transactions that never
went through are counted on the row. After the cell the twelve consistency conditions of Clause 3.3.2 are checked (`tpcc_data.check_rows`).

    uv run --no-project python -I experiments/table_lanes/table_tpcc.py streams --warehouses 10    # the checksums of the parameter streams
"""

import argparse
import datetime
import hashlib
import json
import os
import random
import shutil
import sys
import time
import types
from decimal import Decimal

HERE = os.path.dirname(os.path.abspath(__file__))
for p_ in (os.path.dirname(HERE), HERE):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import client_runner  # noqa: E402
import tpcc_data  # noqa: E402

SEED = "20261207"  # the seed of the published data (datasets/manifest.json); the streams and C_RUN follow from it
CLIENT_COUNTS = (1, 2, 4)  # #1065
# The streams of one cell. Each client goes round its share of the timed stream for the window of `client_runner` (the database gives the order numbers, so a
# transaction can be sent again); the warm-up stream is run at least once. A fresh pilot runs both exactly once.
TRANSACTIONS, WARM = 10000, 500
# Clause 5.2.3, minimum mix: Payment 43 %, Order-Status, Delivery and Stock-Level 4 % each; New-Order is the rest
MIX = {"new_order": 45, "payment": 43, "order_status": 4, "delivery": 4, "stock_level": 4}
READ_ONLY = ("order_status", "stock_level")
MAX_TRIES = client_runner.MAX_RETRIES + 1  # attempts: the first and the retries
RUN_STAMP = "2026-01-02 00:00:00"  # O_ENTRY_D, H_DATE, OL_DELIVERY_D: fixed in the stream, not the database's clock
NOTE = (
    "derived from TPC-C 5.11.0, our own generator and driver, no keying or think times, no terminals; "
    "not comparable to TPC Benchmark Results"
)
# SHA-256 of `stream_bytes(warehouses)` for the published sizes (the test makes them again)
STREAM_SHA256 = {
    10: "e4b9fa371947cb74da736026f9b211f546ba3e064b992c94f5ea7b4364e92c6f",
    100: "78112292fbfb14a576a2f388b8777e58ff6a84fc587a47ca77ea6b011e4f67c5",
}

# ---------------------------------------------------------------- the data, as the engines' loaders read it


def _cols(text):
    return [tuple(c.split(":")) for c in text.split()]


_ADDRESS = "{p}street_1:text {p}street_2:text {p}city:text {p}state:text {p}zip:text"
TABLES = {
    "item": _cols("i_id:int i_im_id:int i_name:text i_price:dec i_data:text"),
    "warehouse": _cols(f"w_id:int w_name:text {_ADDRESS.format(p='w_')} w_tax:rate w_ytd:dec"),
    "district": _cols(
        f"d_id:int d_w_id:int d_name:text {_ADDRESS.format(p='d_')} d_tax:rate d_ytd:dec d_next_o_id:int"
    ),
    "customer": _cols(
        f"c_id:int c_d_id:int c_w_id:int c_last:text c_middle:text c_first:text {_ADDRESS.format(p='c_')} c_phone:text c_since:stamp "
        "c_credit:text c_credit_lim:dec c_discount:rate c_balance:dec c_ytd_payment:dec c_payment_cnt:int c_delivery_cnt:int c_data:text"
    ),
    "history": _cols(
        "h_c_id:int h_c_d_id:int h_c_w_id:int h_d_id:int h_w_id:int h_date:stamp h_amount:dec h_data:text"
    ),
    "stock": _cols(
        "s_i_id:int s_w_id:int s_quantity:int "
        + " ".join(f"s_dist_{d:02d}:text" for d in range(1, 11))
        + " s_ytd:int s_order_cnt:int s_remote_cnt:int s_data:text"
    ),
    "orders": _cols(
        "o_id:int o_d_id:int o_w_id:int o_c_id:int o_entry_d:stamp o_carrier_id:int o_ol_cnt:int o_all_local:int"
    ),
    "new_order": _cols("no_o_id:int no_d_id:int no_w_id:int"),
    "order_line": _cols(
        "ol_o_id:int ol_d_id:int ol_w_id:int ol_number:int ol_i_id:int ol_supply_w_id:int ol_delivery_d:stamp ol_quantity:int "
        "ol_amount:dec ol_dist_info:text"
    ),
}
# the primary keys of Clause 1.3 and the two look-ups by another column (customer by last name, the last order of a customer)
INDEXES = [
    ("item", ["i_id"], True),
    ("warehouse", ["w_id"], True),
    ("district", ["d_w_id", "d_id"], True),
    ("customer", ["c_w_id", "c_d_id", "c_id"], True),
    ("customer", ["c_w_id", "c_d_id", "c_last", "c_first"], False),
    ("stock", ["s_w_id", "s_i_id"], True),
    ("orders", ["o_w_id", "o_d_id", "o_id"], True),
    ("orders", ["o_w_id", "o_d_id", "o_c_id", "o_id"], False),
    ("new_order", ["no_w_id", "no_d_id", "no_o_id"], True),
    ("order_line", ["ol_w_id", "ol_d_id", "ol_o_id", "ol_number"], True),
]


PRIMARY_KEYS = {table: () for table in TABLES} | {
    t: tuple(cols) for t, cols, unique in INDEXES if unique
}  # HISTORY has none


def utc(text):
    """A time stamp of the data or of the stream as a `datetime` in UTC."""
    return datetime.datetime.fromisoformat(text).replace(tzinfo=datetime.timezone.utc)


def read_table(path, table, as_decimal=False):
    """One tuple per line of a tpcc_data.py file (`|` delimited, no trailing delimiter, NULL is the empty field). With `as_decimal`, money and
    rates are exact decimals and time stamps are `datetime` values in UTC, for a database that stores those types."""
    conv = {"int": int, "dec": float, "rate": float}
    if as_decimal:
        conv.update(dec=Decimal, rate=Decimal, stamp=utc)
    kinds = [conv.get(k, str) for _, k in TABLES[table]]
    with open(path, encoding="ascii") as fh:
        for line in fh:
            parts = line.rstrip("\n").split("|")
            if len(parts) != len(kinds):
                raise ValueError(f"{path}: {len(parts)} fields, expected {len(kinds)}")
            yield tuple(None if p == "" else f(p) for f, p in zip(kinds, parts))


SCHEMA = types.SimpleNamespace(
    TABLES=TABLES,
    LOAD_ORDER=tpcc_data.TABLES,
    INDEXES=INDEXES,
    PRIMARY_KEYS=PRIMARY_KEYS,
    read_table=read_table,
    TPCC=True,
)


# the published checksums of the two study sizes (datasets/manifest.json)
MANIFEST = os.path.join(HERE, "..", "..", "datasets", "manifest.json")
PUBLISHED = {10: "tpcc-small", 100: "tpcc-large"}


def data_dir(work, warehouses):
    """The generated data of `warehouses` warehouses under the work folder, made once. It is generated beside its place and renamed there, so two loads cannot
    write into each other's files and a stopped one leaves nothing that looks complete. A folder that is used again is checked (`check_data`)."""
    out = os.path.join(work, f"tpcc-data-{warehouses}")
    if not os.path.exists(os.path.join(out, "tpcc.json")):
        tmp = f"{out}.tmp-{os.getpid()}"
        shutil.rmtree(tmp, ignore_errors=True)
        manifest = tpcc_data.generate(warehouses, SEED, tmp)
        with open(os.path.join(tmp, "tpcc.json"), "w") as fh:
            json.dump(manifest, fh)
        try:
            os.rename(tmp, out)
        except OSError:  # another load put its copy there first
            shutil.rmtree(tmp, ignore_errors=True)
    check_data(out, warehouses)
    return out


def check_data(out, warehouses):
    """Stop unless every file of the folder has the SHA-256 its `tpcc.json` states and, for a study size, the published one."""
    with open(os.path.join(out, "tpcc.json")) as fh:
        made = json.load(fh)["files"]
    wanted = [("tpcc.json", {name: f["sha256"] for name, f in made.items()})]
    if warehouses in PUBLISHED:
        with open(MANIFEST) as fh:
            entry = next(d for d in json.load(fh)["datasets"] if d["id"] == PUBLISHED[warehouses])
        published = {os.path.basename(f["path"]): f["sha256"] for f in entry["files"]}
        wanted.append(("datasets/manifest.json", published))
    for table in tpcc_data.TABLES:
        name = table + ".tbl"
        with open(os.path.join(out, name), "rb") as fh:
            got = hashlib.file_digest(fh, "sha256").hexdigest()
        for source, sums in wanted:
            if sums.get(name) != got:
                raise SystemExit(
                    f"{out}/{name} does not have the SHA-256 in {source}: delete the folder and load again"
                )


# ---------------------------------------------------------------- the parameter streams


def c_run(seed):
    """C_RUN of C_LAST (Clause 2.1.6.1): |C_RUN - C_LOAD| in [65, 119], without 96 and 112."""
    load = tpcc_data.c_load(seed)
    ok = [c for c in range(256) if 65 <= abs(c - load) <= 119 and abs(c - load) not in (96, 112)]
    return random.Random(f"{seed}/c_run").choice(ok)


def stream(warehouses, n, label="timed", seed=SEED):
    """`n` transactions, each `[type, params]`: the mix as shuffled decks of 100 (Clause 5.2.4.2), the input values of Clauses 2.4.1 to 2.8.1.
    Without terminals the home warehouse and district are drawn for every transaction."""
    rng = random.Random(f"{seed}/stream/{label}/{warehouses}")
    consts = random.Random(f"{seed}/c_run_ids")
    c_last, c_id, i_id = c_run(seed), consts.randrange(1024), consts.randrange(8192)
    other = lambda w: rng.choice([x for x in range(1, warehouses + 1) if x != w]) if warehouses > 1 else w  # noqa: E731

    def customer():  # Clause 2.5.1.2: 60 % by last name
        if rng.randint(1, 100) <= 60:
            return {"c_last": tpcc_data.last_name(tpcc_data.nurand(rng, 255, 0, 999, c_last))}
        return {"c_id": tpcc_data.nurand(rng, 1023, 1, 3000, c_id)}

    out, deck = [], []
    for _ in range(n):
        if not deck:
            deck = [t for t, share in MIX.items() for _ in range(share)]
            rng.shuffle(deck)
        t = deck.pop()
        w, d = rng.randint(1, warehouses), rng.randint(1, tpcc_data.DISTRICTS)
        p = {"w": w, "d": d}
        if t == "new_order":
            p["c_id"] = tpcc_data.nurand(rng, 1023, 1, 3000, c_id)
            lines = []
            for _ in range(rng.randint(5, 15)):
                item = tpcc_data.nurand(rng, 8191, 1, tpcc_data.ITEMS, i_id)
                supply = w if rng.randint(1, 100) > 1 else other(w)  # 1 % of the order lines from a remote warehouse
                lines.append([item, supply, rng.randint(1, 10)])
            if rng.randint(1, 100) == 1:  # Clause 2.4.1.4: 1 % have an unused item number and roll back
                lines[-1][0] = tpcc_data.ITEMS + 1
                p["rollback"] = True
            p["lines"] = lines
        elif t == "payment":
            if rng.randint(1, 100) <= 85:  # Clause 2.5.1.2: 15 % pay for a customer of another district
                p.update(c_w=w, c_d=d)
            else:
                p.update(c_w=other(w), c_d=rng.randint(1, tpcc_data.DISTRICTS))
            p.update(customer(), amount=rng.randint(100, 500000) / 100)
        elif t == "order_status":
            p.update(customer())
        elif t == "delivery":
            p = {"w": w, "carrier": rng.randint(1, 10)}
        else:
            p["threshold"] = rng.randint(10, 20)
        out.append([t, p])
    return out


def _lines(transactions):
    return "".join(json.dumps(x, sort_keys=True, separators=(",", ":")) + "\n" for x in transactions).encode()


def stream_bytes(warehouses):
    return _lines(stream(warehouses, WARM, "warm") + stream(warehouses, TRANSACTIONS))


def stream_sha256(warehouses):
    return hashlib.sha256(stream_bytes(warehouses)).hexdigest()


# ---------------------------------------------------------------- the dialects: everything that differs between databases

STOCK_LEVEL_JOIN = (
    "SELECT count(DISTINCT s_i_id) FROM order_line, stock WHERE ol_w_id = ? AND ol_d_id = ? AND ol_o_id >= ? AND ol_o_id < ? "
    "AND s_w_id = ? AND s_i_id = ol_i_id AND s_quantity < ?"
)


def exact_money(self, amount):
    return Decimal(f"{amount:.2f}")  # the columns are `DECIMAL`: bind the exact decimal, not the float


class Dialect:
    """SQLite and HumemDB: one writer at a time, so serializable; writers queue for the lock."""

    isolation = "serializable (one writer)"
    first_name_order = "c_first"  # byte order, so position n/2 is the same customer on every database (SQLite and DuckDB compare that way)

    def money(self, amount):
        """An amount of the stream or of the session (two decimals) as this database binds money."""
        return amount

    def open(self, eng):
        pass

    def commit(self, eng):
        eng.commit()

    def rollback(self, eng):
        eng.rollback()

    def is_conflict(self, eng, exc):
        return eng.is_conflict(exc)

    def begin(self, eng, read_only):
        if eng.name == "sqlite" and read_only:
            eng.exec("BEGIN")  # a reader does not take the write lock the lane's writers take at BEGIN IMMEDIATE
        else:
            eng.begin()

    def stock_level(self, run, w, d, low, high, threshold):
        return run(STOCK_LEVEL_JOIN, (w, d, low, high, w, threshold))[0][0]


class HumemDB(Dialect):
    def begin(self, eng, read_only):
        eng.begin(read_only=read_only)  # a read-only block takes no write lock, as SQLite's deferred `BEGIN` above


class DuckDB(Dialect):
    isolation = "snapshot"  # TPC-C is serializable under snapshot isolation (Fekete et al., TODS 2005)
    money = exact_money


class PostgreSQL(Dialect):
    # PostgreSQL's REPEATABLE READ is snapshot isolation, the level of the other multi-version databases here, and TPC-C is serializable under snapshot isolation
    # (Fekete et al., TODS 2005), which meets Clause 3.4.1
    isolation = "snapshot (REPEATABLE READ)"
    first_name_order = 'c_first COLLATE "C"'  # not the database's locale, which sorts mixed case differently
    money = exact_money

    def begin(self, eng, read_only):
        eng.exec("BEGIN ISOLATION LEVEL REPEATABLE READ")


def document_engines():
    """{engine: (dialect, session)} of the engines that take no SQL (table_tpcc_docs.py, which builds on this module)."""
    import table_tpcc_docs

    return table_tpcc_docs.ENGINES


def dialect(name):
    if name in document_engines():
        return document_engines()[name][0]()
    return {"duckdb": DuckDB, "humemdb": HumemDB, "humemdb_server": HumemDB, "postgresql": PostgreSQL}.get(
        name, Dialect
    )()


# ---------------------------------------------------------------- the transactions


def session(eng, max_tries=MAX_TRIES):
    """One client of a TPC-C cell on the open engine."""
    documents = document_engines()
    client = (documents[eng.name][1] if eng.name in documents else TpccSession)(eng)
    client.max_tries = max_tries
    return client


class Unused(Exception):
    """New-Order met an unused item number: the transaction rolls back (Clause 2.4.2.3)."""


class TpccSession:
    """One client of a TPC-C cell. `op([type, params])` runs one transaction and returns `(type, status, retries, seconds, district ids delivered)`."""

    max_tries = MAX_TRIES

    def __init__(self, eng):
        self.eng, self.dialect = eng, dialect(eng.name)
        self.dialect.open(eng)

    def q(self, sql, params=()):
        return self.eng.fetch(sql.replace("?", self.eng.ph), params)

    def x(self, sql, params=()):
        self.eng.exec(sql.replace("?", self.eng.ph), params)

    def op(self, txn):
        kind, p = txn
        t0, retries, delay = time.perf_counter(), 0, client_runner.BACKOFF_S
        while True:
            done = []
            try:
                self.dialect.begin(self.eng, kind in READ_ONLY)
                try:
                    getattr(self, kind)(p, done)
                except Unused:
                    self.dialect.rollback(self.eng)
                    return kind, "rolled back", retries, time.perf_counter() - t0, []
                except client_runner.WrongAnswer:
                    # the read counts only if the database lets its transaction stand: one that it refuses at commit is run again like any conflict
                    try:
                        self.dialect.commit(self.eng)
                    except Exception as e:
                        if self.dialect.is_conflict(self.eng, e):
                            raise
                    raise
                self.dialect.commit(self.eng)
                return kind, "committed", retries, time.perf_counter() - t0, done
            except Exception as e:
                try:
                    self.dialect.rollback(self.eng)
                except Exception:  # noqa: BLE001 - a failed commit has already ended the transaction
                    pass
                if not self.dialect.is_conflict(self.eng, e):
                    raise
            if retries + 1 >= self.max_tries:
                return kind, "failed", retries, time.perf_counter() - t0, []
            retries += 1
            time.sleep(delay)
            delay = min(delay * 2, client_runner.BACKOFF_MAX_S)

    def close(self):
        self.eng.client_close()

    def found(self, rows, what, key):
        """`rows`, the answer to a read whose row must exist. No row, or a NULL first value (a sum over no rows), is a wrong answer of the database."""
        if not rows or rows[0][0] is None:
            raise client_runner.WrongAnswer(f"TPC-C: no row in {what} for the key {key}, which must have one")
        return rows

    def rows(self, table, cols, eq):
        """For the check: the rows of the table with `eq`, as tuples in the order of `cols`."""
        where = " WHERE " + " AND ".join(f"{c} = ?" for c in eq) if eq else ""
        return self.q(f"SELECT {', '.join(cols)} FROM {table}{where}", tuple(eq.values()))

    def _customer(self, w, d, p):
        if "c_id" in p:
            return p["c_id"]
        # Clause 2.5.2.2: of the customers with this last name, in the order of C_FIRST, the one at position n/2 rounded up
        rows = self.q(
            "SELECT c_id, c_first FROM customer WHERE c_w_id = ? AND c_d_id = ? AND c_last = ? ORDER BY "
            + self.dialect.first_name_order,
            (w, d, p["c_last"]),
        )
        self.found(rows, "customer", (w, d, p["c_last"]))
        return rows[(len(rows) - 1) // 2][0]

    def new_order(self, p, done):  # Clause 2.4.2
        w, d, c = p["w"], p["d"], p["c_id"]
        self.found(self.q("SELECT w_tax FROM warehouse WHERE w_id = ?", (w,)), "warehouse", (w,))
        # the write comes first, so the district row is taken before it is read
        self.x("UPDATE district SET d_next_o_id = d_next_o_id + 1 WHERE d_w_id = ? AND d_id = ?", (w, d))
        district = self.q("SELECT d_next_o_id, d_tax FROM district WHERE d_w_id = ? AND d_id = ?", (w, d))
        o = self.found(district, "district", (w, d))[0][0] - 1
        customer = self.q(
            "SELECT c_discount, c_last, c_credit FROM customer WHERE c_w_id = ? AND c_d_id = ? AND c_id = ?", (w, d, c)
        )
        self.found(customer, "customer", (w, d, c))
        local = int(all(s == w for _, s, _ in p["lines"]))
        self.x(
            "INSERT INTO orders (o_id, o_d_id, o_w_id, o_c_id, o_entry_d, o_carrier_id, o_ol_cnt, o_all_local) VALUES (?, ?, ?, ?, ?, NULL, ?, ?)",
            (o, d, w, c, RUN_STAMP, len(p["lines"]), local),
        )
        self.x("INSERT INTO new_order (no_o_id, no_d_id, no_w_id) VALUES (?, ?, ?)", (o, d, w))
        for n, (item, supply, qty) in enumerate(p["lines"], 1):
            found = self.q("SELECT i_price, i_name, i_data FROM item WHERE i_id = ?", (item,))
            if not found:
                raise Unused
            stock = self.q(
                f"SELECT s_quantity, s_dist_{d:02d}, s_data FROM stock WHERE s_i_id = ? AND s_w_id = ?", (item, supply)
            )
            have, dist = self.found(stock, "stock", (item, supply))[0][:2]
            have = have - qty if have >= qty + 10 else have - qty + 91
            self.x(
                "UPDATE stock SET s_quantity = ?, s_ytd = s_ytd + ?, s_order_cnt = s_order_cnt + 1, s_remote_cnt = s_remote_cnt + ? "
                "WHERE s_i_id = ? AND s_w_id = ?",
                (have, qty, int(supply != w), item, supply),
            )
            self.x(
                "INSERT INTO order_line (ol_o_id, ol_d_id, ol_w_id, ol_number, ol_i_id, ol_supply_w_id, ol_delivery_d, ol_quantity, ol_amount, ol_dist_info) "
                "VALUES (?, ?, ?, ?, ?, ?, NULL, ?, ?, ?)",
                (o, d, w, n, item, supply, qty, self.dialect.money(round(qty * float(found[0][0]), 2)), dist),
            )

    def payment(self, p, done):  # Clause 2.5.2
        w, d, cw, cd, amount = p["w"], p["d"], p["c_w"], p["c_d"], self.dialect.money(p["amount"])
        self.x("UPDATE warehouse SET w_ytd = w_ytd + ? WHERE w_id = ?", (amount, w))
        warehouse = self.q(
            "SELECT w_name, w_street_1, w_street_2, w_city, w_state, w_zip FROM warehouse WHERE w_id = ?", (w,)
        )
        w_name = self.found(warehouse, "warehouse", (w,))[0][0]
        self.x("UPDATE district SET d_ytd = d_ytd + ? WHERE d_w_id = ? AND d_id = ?", (amount, w, d))
        district = self.q(
            "SELECT d_name, d_street_1, d_street_2, d_city, d_state, d_zip FROM district WHERE d_w_id = ? AND d_id = ?",
            (w, d),
        )
        d_name = self.found(district, "district", (w, d))[0][0]
        c = self._customer(cw, cd, p)
        self.x(
            "UPDATE customer SET c_balance = c_balance - ?, c_ytd_payment = c_ytd_payment + ?, c_payment_cnt = c_payment_cnt + 1 "
            "WHERE c_w_id = ? AND c_d_id = ? AND c_id = ?",
            (amount, amount, cw, cd, c),
        )
        customer = self.q(
            "SELECT c_credit, c_first, c_middle, c_last, c_balance FROM customer WHERE c_w_id = ? AND c_d_id = ? AND c_id = ?",
            (cw, cd, c),
        )
        credit = self.found(customer, "customer", (cw, cd, c))[0][0]
        if credit == "BC":
            data_row = self.q("SELECT c_data FROM customer WHERE c_w_id = ? AND c_d_id = ? AND c_id = ?", (cw, cd, c))
            old = self.found(data_row, "customer", (cw, cd, c))[0][0]
            data = f"{c} {cd} {cw} {d} {w} {amount:.2f} {old}"[:500]
            self.x("UPDATE customer SET c_data = ? WHERE c_w_id = ? AND c_d_id = ? AND c_id = ?", (data, cw, cd, c))
        self.x(
            "INSERT INTO history (h_c_id, h_c_d_id, h_c_w_id, h_d_id, h_w_id, h_date, h_amount, h_data) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (c, cd, cw, d, w, RUN_STAMP, amount, f"{w_name}    {d_name}"),
        )

    def order_status(self, p, done):  # Clause 2.6.2
        w, d = p["w"], p["d"]
        c = self._customer(w, d, p)
        customer = self.q(
            "SELECT c_balance, c_first, c_middle, c_last FROM customer WHERE c_w_id = ? AND c_d_id = ? AND c_id = ?",
            (w, d, c),
        )
        self.found(customer, "customer", (w, d, c))
        last = self.q(
            "SELECT o_id, o_entry_d, o_carrier_id FROM orders WHERE o_w_id = ? AND o_d_id = ? AND o_c_id = ? ORDER BY o_id DESC LIMIT 1",
            (w, d, c),
        )
        self.q(
            "SELECT ol_i_id, ol_supply_w_id, ol_quantity, ol_amount, ol_delivery_d FROM order_line WHERE ol_w_id = ? AND ol_d_id = ? AND ol_o_id = ?",
            (w, d, self.found(last, "orders of the customer", (w, d, c))[0][0]),
        )

    def delivery(self, p, done):  # Clause 2.7.4, the ten districts in one database transaction
        w = p["w"]
        for d in range(1, tpcc_data.DISTRICTS + 1):
            oldest = self.q(
                "SELECT no_o_id FROM new_order WHERE no_w_id = ? AND no_d_id = ? ORDER BY no_o_id LIMIT 1", (w, d)
            )
            if not oldest:
                continue  # Clause 2.7.4.2: a district with no new order is skipped
            o = oldest[0][0]
            key = (w, d, o)
            self.x("DELETE FROM new_order WHERE no_w_id = ? AND no_d_id = ? AND no_o_id = ?", key)
            order = self.q("SELECT o_c_id FROM orders WHERE o_w_id = ? AND o_d_id = ? AND o_id = ?", key)
            c = self.found(order, "orders", key)[0][0]
            self.x(
                "UPDATE orders SET o_carrier_id = ? WHERE o_w_id = ? AND o_d_id = ? AND o_id = ?", (p["carrier"], *key)
            )
            self.x(
                "UPDATE order_line SET ol_delivery_d = ? WHERE ol_w_id = ? AND ol_d_id = ? AND ol_o_id = ?",
                (RUN_STAMP, *key),
            )
            lines = self.q(
                "SELECT sum(ol_amount) FROM order_line WHERE ol_w_id = ? AND ol_d_id = ? AND ol_o_id = ?", key
            )
            total = self.found(lines, "order_line", key)[0][0]
            self.x(
                "UPDATE customer SET c_balance = c_balance + ?, c_delivery_cnt = c_delivery_cnt + 1 WHERE c_w_id = ? AND c_d_id = ? AND c_id = ?",
                (self.dialect.money(round(float(total), 2)), w, d, c),
            )
            done.append((w, d))

    def stock_level(self, p, done):  # Clause 2.8.2
        w, d = p["w"], p["d"]
        district = self.q("SELECT d_next_o_id FROM district WHERE d_w_id = ? AND d_id = ?", (w, d))
        nxt = self.found(district, "district", (w, d))[0][0]
        self.dialect.stock_level(self.q, w, d, nxt - 20, nxt, p["threshold"])


def process_client(backend, ctor, state, max_tries):
    import table_engines

    eng = table_engines.ENGINES[backend](**ctor)
    eng.__dict__.update(state)
    eng.client_connect(True)
    return session(eng, max_tries)


def thread_client(engine, max_tries):
    return session(engine.client_thread_copy(), max_tries)


def opener(eng, mode, max_tries=MAX_TRIES):
    if mode == "threads":
        return thread_client, {"engine": eng, "max_tries": max_tries}
    ctor = {"cpus": eng.cpus, "mem_gb": eng.mem_gb, "durability": eng.durability}
    return process_client, {"backend": eng.name, "ctor": ctor, "state": eng.client_state(), "max_tries": max_tries}


# ---------------------------------------------------------------- the check and the cell

# the columns that split a table into answers of one district each
_PARTS = {
    "warehouse": ("w_id",),
    "district": ("d_w_id",),
    "customer": ("c_w_id", "c_d_id"),
    "history": (),  # it has no index: one pass over the whole table
    "orders": ("o_w_id", "o_d_id"),
    "new_order": ("no_w_id", "no_d_id"),
    "order_line": ("ol_w_id", "ol_d_id"),
}


def warehouses_of(eng):
    return len(session(eng).rows("warehouse", ["w_id"], {}))


def check(eng, warehouses, delivered=None):
    """The twelve consistency conditions on the database as it stands; the list of failures."""
    reader = session(eng)

    def rows(table):
        cols = [c for c, _ in TABLES[table]]
        part = _PARTS[table]
        if not part:
            keys = [()]
        elif len(part) == 1:
            keys = [(w,) for w in range(1, warehouses + 1)]
        else:
            keys = [(w, d) for w in range(1, warehouses + 1) for d in range(1, tpcc_data.DISTRICTS + 1)]
        for key in keys:
            for r in reader.rows(table, cols, dict(zip(part, key))):
                yield ["" if v is None else str(v) for v in r]

    return tpcc_data.check_rows(warehouses, rows, delivered)


def verdict(eng, pending):
    """`answer_ok` and `answer_note` of a cell, from the open database and what `run_cell` left in `pending_check`."""
    delivered = {(w, d): n for w, d, n in pending["delivered"]}
    bad = check(eng, pending["warehouses"], delivered)
    if pending["rolled_back"] != pending["rollbacks_due"]:
        bad.append(
            f"{pending['rolled_back']} New-Order transactions rolled back, the stream has {pending['rollbacks_due']} that must"
        )
    note = "; ".join(bad[:5]) + (f" ({len(bad)} violations)" if len(bad) > 5 else "")
    return {"answer_ok": not bad, "answer_note": note}


def check_store(eng, pending):
    """The check in its own process: open the store the cell left behind, as it is, and give the verdict. `close` then removes it."""
    eng.schema = SCHEMA
    eng.reopen(pending["run_dir"], pending["run_vol"])
    try:
        dialect(eng.name).open(eng)
        return verdict(eng, pending)
    finally:
        eng.close()


def is_tpcc(workload):
    return workload.split(".")[0] == "tpcc"


def scale_of(warehouses):
    """The scale name of the TPC-C cells and of their store. The two study sizes are `tpcc_small` (10 warehouses) and `tpcc_large` (100, it takes the large limits of
    the harness); any other number has its own name, so its rows are never pooled with theirs."""
    return {10: "tpcc_small", 100: "tpcc_large"}.get(warehouses, f"tpcc_{warehouses}w")


def workload_of(clients):
    """The count is in the id at 1 client too: it puts the cell in the part of a mixed pass that holds the other counts, on the same CPU quota (#1065)."""
    return client_runner.with_clients("tpcc", clients)


def clients_of(workload):
    return client_runner.split(workload)[1]


def _pct(xs, q):
    v = client_runner.percentile(xs, q)
    return None if v is None else v * 1000


def _verified_stream(got, warm, timed, clients):
    """Require one correct outcome at each assigned position, including deliberate rollbacks."""
    if got["runs"] != [1] * len(timed) or got["per_client"] != [len(timed[i::clients]) for i in range(clients)]:
        return False
    for field, items in (("answers", timed), ("warm_answers", warm)):
        actual = sorted((i, result[0], result[1]) for i, result in got[field])
        expected = [
            (i, kind, "rolled back" if params.get("rollback") else "committed")
            for i, (kind, params) in enumerate(items)
        ]
        if actual != expected:
            return False
    return True


def run_cell(eng, cell, row, transactions=TRANSACTIONS, warm=WARM, *, pilot=False, lane_retries=False):
    """Run the mix with the cell's number of clients, for the warm-up and the window of `client_runner` (a pilot: each stream once). Fills `row`, and leaves in `row["pending_check"]` what the check of the database needs. The check is not
    part of the cell: the driver runs it in a process of its own after the cell has ended (`check_store`), so it is in none of the cell's figures or limits."""
    clients = clients_of(cell["workload"])
    warehouses = warehouses_of(eng)
    if cell.get("tpcc_warehouses", warehouses) != warehouses:
        raise RuntimeError(
            f"the store holds {warehouses} warehouses, the cell asks for {cell['tpcc_warehouses']}: load it again"
        )
    warm_list, timed = stream(warehouses, warm, "warm"), stream(warehouses, transactions)
    mode = eng.client_mode(True)
    # Keep the original table lane's policy. Fresh pilots expose the first conflict by default.
    max_tries = 1 if pilot and not lane_retries else MAX_TRIES
    client_runner.announce(row, clients, mode)
    got = client_runner.run(
        opener(eng, mode, max_tries),
        warm_list,
        timed,
        mode,
        cap=True,
        clients=clients,
        run_s=0 if pilot else None,
        keep_all=True,  # the check of the database counts what every transaction did
        one_pass=pilot,
    )
    if pilot:
        row["max_tries"] = max_tries
        row["warm_failed"] = sum(a[1] == "failed" for _, a in got["warm_answers"])
        row["warm_retries"] = sum(a[2] for _, a in got["warm_answers"])
        row["per_client"] = got["per_client"]
        row["client_windows_overlap"] = got["client_windows_overlap"]
        row["stream_verified"] = _verified_stream(got, warm_list, timed, clients)
    answers = [a for _, a in got["answers"]]
    everything = answers + [a for _, a in got["warm_answers"]]
    delivered = {}
    for a in everything:
        for key in a[4]:
            delivered[key] = delivered.get(key, 0) + 1
    want = sum(bool(p.get("rollback")) for _, p in _paired(got, warm_list, timed))
    rolled, failed = (sum(a[1] == s for a in everything) for s in ("rolled back", "failed"))
    lost = sum(a[1] == "failed" and bool(p.get("rollback")) for (i, a), p in _paired(got, warm_list, timed))
    if pilot:
        row["planned_rollbacks"] = want
        row["failed_before_rollback"] = lost

    pending = {
        "warehouses": warehouses,
        "delivered": [[w, d, n] for (w, d), n in sorted(delivered.items())],
        "rolled_back": rolled,
        "rollbacks_due": want - lost,
    }

    by_type = {}
    for t in MIX:
        mine = [a for a in answers if a[0] == t]
        lat = sorted(a[3] for a in mine if a[1] != "failed")
        by_type[t] = {
            "count": len(mine),
            **{s.replace(" ", "_"): sum(a[1] == s for a in mine) for s in ("committed", "rolled back", "failed")},
            "retries": sum(a[2] for a in mine),
            "median_ms": _pct(lat, 0.5),
            **client_runner.tail_fields([x * 1000 for x in lat]),
        }
    lat = sorted(a[3] for a in answers if a[1] != "failed")
    # a transaction that never went through is not throughput
    metrics = {"ops_per_s": len(lat) / got["wall_s"] if got["wall_s"] else None}  # the figure; latency is beside it
    row.update(
        {
            "ops": len(answers),
            "warm_ops": got["warm_ops"],
            "run_limit_s": 0 if pilot else client_runner.run_seconds(),
            "clients": clients,
            "client_mode": mode,
            "total_s": got["wall_s"],
            "ops_after_window": got["ops_after_window"],
            "latency_samples": len(lat),  # `ops` counts the failed transactions too
            "median_ms": _pct(lat, 0.5),
            **metrics,
            **client_runner.tail_fields([x * 1000 for x in lat]),
            "retries": sum(a[2] for a in everything),
            "failed_transactions": failed,
            "transactions": by_type,
            "isolation": dialect(eng.name).isolation,
            "tpcc_warehouses": warehouses,
            "tpcc_stream_sha256": hashlib.sha256(_lines(warm_list + timed)).hexdigest(),
            "tpcc_note": NOTE,
            "pending_check": pending,
            "metrics": metrics,
        }
    )
    return row


def _paired(got, warm_list, timed):
    for part, items in (("answers", timed), ("warm_answers", warm_list)):
        for i, a in got[part]:
            yield (i, a), items[i][1]


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("streams", help="the SHA-256 of the parameter stream of a size; --out writes the stream")
    s.add_argument("--warehouses", type=int, required=True)
    s.add_argument("--out", default="")
    a = ap.parse_args()
    data = stream_bytes(a.warehouses)
    if a.out:
        with open(a.out, "wb") as fh:
            fh.write(data)
    print(hashlib.sha256(data).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
