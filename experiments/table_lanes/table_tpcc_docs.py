"""TPC-C on the document and multi-model engines that take no SQL (humemai/mmdbbench#993): MongoDB, ArangoDB, and SurrealDB.

The stream, the mix, the retry loop, and the consistency check are `table_tpcc.py`'s. `DocSession` writes the five transactions once, as the same steps in the same
order as the SQL ones, over a few operations on documents (`where`, `change`, `put`, `drop`, `total`, `low_stock`), and each database gives those in its own language
inside its own multi-statement transaction. A document holds one row, with the column names as fields.

  mongodb              a session's `start_transaction` with read concern `snapshot`, on a replica set of one (the vendor's documentation, "Transactions")
  arangodb             a stream transaction ("Stream Transactions")
  surrealdb            a transaction the client holds open on the WebSocket connection (`begin_transaction`)
  surrealdb_embedded   the in-process SDK has no transaction the client can hold open, so each transaction is one `BEGIN; ...; COMMIT;` query (`SurrealScripts`)
"""

from decimal import Decimal

import table_tpcc as tpcc

DISTRICTS = tpcc.tpcc_data.DISTRICTS


# ---------------------------------------------------------------- what the row says, and how each engine is asked


class Exact(tpcc.Dialect):
    """A database that stores money and rates as exact decimals and time stamps in its own date type: the session binds those, never a float."""

    exact = True


class Mongo(Exact):
    isolation = "snapshot (read concern `snapshot`; committed at the class's write concern w:1, and MongoDB promises a majority-committed snapshot only at w:majority)"

    def open(self, eng):
        eng.read_concern = "snapshot"

    def begin(self, eng, read_only):
        eng.begin()


class Arango(tpcc.Dialect):
    exact = False
    isolation = "snapshot (stream transaction on a single server)"

    def begin(self, eng, read_only):
        eng.begin()


class Surreal(Exact):
    isolation = "snapshot (SurrealDB offers no SERIALIZABLE on SurrealKV)"

    def begin(self, eng, read_only):
        eng.txn = eng.cx.begin_transaction()

    def commit(self, eng):
        txn, eng.txn = eng.txn, None
        txn.commit()

    def rollback(self, eng):
        txn, eng.txn = getattr(eng, "txn", None), None
        if txn is not None:
            txn.cancel()


class SurrealScripts(Surreal):
    isolation = "snapshot (SurrealDB offers no SERIALIZABLE on SurrealKV); each transaction is one BEGIN..COMMIT query, the embedded SDK holds none open"

    def begin(self, eng, read_only):
        pass

    def commit(self, eng):
        pass

    def rollback(self, eng):
        pass


# ---------------------------------------------------------------- the transactions, once


class DocSession(tpcc.TpccSession):
    """The five transactions over documents. `key` and `eq` are {column: value}; `between` is (column, from, below)."""

    def where(self, table, eq, cols, order=None, desc=False, limit=None):
        raise NotImplementedError

    def change(self, table, eq, sets=None, incs=None):
        raise NotImplementedError

    def put(self, table, row):
        raise NotImplementedError

    def drop(self, table, key):
        raise NotImplementedError

    def total(self, table, eq, col):
        raise NotImplementedError

    def low_stock(self, w, d, low, high, threshold):
        raise NotImplementedError

    def money(self, amount):
        """An amount of the stream (two decimals) as the database stores money."""
        return Decimal(f"{amount:.2f}") if self.dialect.exact else amount

    @property
    def stamp(self):
        return tpcc.utc(tpcc.RUN_STAMP) if self.dialect.exact else tpcc.RUN_STAMP

    def one(self, table, key, cols):
        rows = self.where(table, key, cols)
        return rows[0] if rows else None

    def must(self, rows, table, key):
        """The first of `rows`, the answer to a read whose row must exist: `found` for documents."""
        if not rows:
            raise tpcc.client_runner.WrongAnswer(
                f"TPC-C: no row in {table} for the key {tuple(key.values())}, which must have one"
            )
        return rows[0]

    def rows(self, table, cols, eq):
        """For the check: the rows of the table with `eq`, as tuples in the order of `cols`, outside any transaction."""
        return [tuple(r.get(c) for c in cols) for r in self.where(table, eq, cols)]

    def _customer(self, w, d, p):
        if "c_id" in p:
            return p["c_id"]
        # Clause 2.5.2.2; every engine sorts C_FIRST by its bytes here
        rows = self.where(
            "customer", {"c_w_id": w, "c_d_id": d, "c_last": p["c_last"]}, ["c_id", "c_first"], order="c_first"
        )
        self.must(rows, "customer", {"c_w_id": w, "c_d_id": d, "c_last": p["c_last"]})
        return rows[(len(rows) - 1) // 2]["c_id"]

    def new_order(self, p, done):
        w, d, c = p["w"], p["d"], p["c_id"]
        district = {"d_w_id": w, "d_id": d}
        self.must(self.where("warehouse", {"w_id": w}, ["w_tax"]), "warehouse", {"w_id": w})
        self.change("district", district, incs={"d_next_o_id": 1})
        o = (
            self.must(self.where("district", district, ["d_next_o_id", "d_tax"]), "district", district)["d_next_o_id"]
            - 1
        )
        customer = {"c_w_id": w, "c_d_id": d, "c_id": c}
        self.must(self.where("customer", customer, ["c_discount", "c_last", "c_credit"]), "customer", customer)
        local = int(all(s == w for _, s, _ in p["lines"]))
        self.put(
            "orders",
            {
                "o_id": o,
                "o_d_id": d,
                "o_w_id": w,
                "o_c_id": c,
                "o_entry_d": self.stamp,
                "o_carrier_id": None,
                "o_ol_cnt": len(p["lines"]),
                "o_all_local": local,
            },
        )
        self.put("new_order", {"no_o_id": o, "no_d_id": d, "no_w_id": w})
        dist = f"s_dist_{d:02d}"
        for n, (item, supply, qty) in enumerate(p["lines"], 1):
            found = self.one("item", {"i_id": item}, ["i_price", "i_name", "i_data"])
            if not found:
                raise tpcc.Unused
            stock = {"s_w_id": supply, "s_i_id": item}
            s = self.must(self.where("stock", stock, ["s_quantity", dist, "s_data"]), "stock", stock)
            have = s["s_quantity"]
            have = have - qty if have >= qty + 10 else have - qty + 91
            self.change(
                "stock", stock, {"s_quantity": have}, {"s_ytd": qty, "s_order_cnt": 1, "s_remote_cnt": int(supply != w)}
            )
            self.put(
                "order_line",
                {"ol_o_id": o, "ol_d_id": d, "ol_w_id": w, "ol_number": n, "ol_i_id": item, "ol_supply_w_id": supply, "ol_delivery_d": None,
                 "ol_quantity": qty, "ol_amount": qty * found["i_price"] if self.dialect.exact else round(qty * float(found["i_price"]), 2), "ol_dist_info": s[dist]},
            )  # fmt: skip

    def payment(self, p, done):
        w, d, cw, cd, amount = p["w"], p["d"], p["c_w"], p["c_d"], self.money(p["amount"])
        self.change("warehouse", {"w_id": w}, incs={"w_ytd": amount})
        warehouse = self.where(
            "warehouse", {"w_id": w}, ["w_name", "w_street_1", "w_street_2", "w_city", "w_state", "w_zip"]
        )
        w_name = self.must(warehouse, "warehouse", {"w_id": w})["w_name"]
        district = {"d_w_id": w, "d_id": d}
        self.change("district", district, incs={"d_ytd": amount})
        row = self.where("district", district, ["d_name", "d_street_1", "d_street_2", "d_city", "d_state", "d_zip"])
        d_name = self.must(row, "district", district)["d_name"]
        c = self._customer(cw, cd, p)
        customer = {"c_w_id": cw, "c_d_id": cd, "c_id": c}
        self.change("customer", customer, incs={"c_balance": -amount, "c_ytd_payment": amount, "c_payment_cnt": 1})
        row = self.where("customer", customer, ["c_credit", "c_first", "c_middle", "c_last", "c_balance"])
        credit = self.must(row, "customer", customer)["c_credit"]
        if credit == "BC":
            old = self.must(self.where("customer", customer, ["c_data"]), "customer", customer)["c_data"]
            self.change("customer", customer, {"c_data": f"{c} {cd} {cw} {d} {w} {amount:.2f} {old}"[:500]})
        self.put(
            "history",
            {
                "h_c_id": c,
                "h_c_d_id": cd,
                "h_c_w_id": cw,
                "h_d_id": d,
                "h_w_id": w,
                "h_date": self.stamp,
                "h_amount": amount,
                "h_data": f"{w_name}    {d_name}",
            },
        )

    def order_status(self, p, done):
        w, d = p["w"], p["d"]
        c = self._customer(w, d, p)
        customer = {"c_w_id": w, "c_d_id": d, "c_id": c}
        self.must(
            self.where("customer", customer, ["c_balance", "c_first", "c_middle", "c_last"]), "customer", customer
        )
        last = self.where(
            "orders",
            {"o_w_id": w, "o_d_id": d, "o_c_id": c},
            ["o_id", "o_entry_d", "o_carrier_id"],
            order="o_id",
            desc=True,
            limit=1,
        )
        self.where(
            "order_line",
            {
                "ol_w_id": w,
                "ol_d_id": d,
                "ol_o_id": self.must(last, "orders", {"o_w_id": w, "o_d_id": d, "o_c_id": c})["o_id"],
            },
            ["ol_i_id", "ol_supply_w_id", "ol_quantity", "ol_amount", "ol_delivery_d"],
        )

    def delivery(self, p, done):
        w = p["w"]
        for d in range(1, DISTRICTS + 1):
            oldest = self.where("new_order", {"no_w_id": w, "no_d_id": d}, ["no_o_id"], order="no_o_id", limit=1)
            if not oldest:
                continue
            o = oldest[0]["no_o_id"]
            self.drop("new_order", {"no_w_id": w, "no_d_id": d, "no_o_id": o})
            order = {"o_w_id": w, "o_d_id": d, "o_id": o}
            c = self.must(self.where("orders", order, ["o_c_id"]), "orders", order)["o_c_id"]
            self.change("orders", order, {"o_carrier_id": p["carrier"]})
            lines = {"ol_w_id": w, "ol_d_id": d, "ol_o_id": o}
            self.change("order_line", lines, {"ol_delivery_d": self.stamp})
            total = self.total("order_line", lines, "ol_amount")
            self.must(
                [total] if total else [], "order_line", lines
            )  # every line has an amount above 0: no sum, or 0, is no line
            self.change(
                "customer",
                {"c_w_id": w, "c_d_id": d, "c_id": c},
                incs={"c_balance": total if self.dialect.exact else round(float(total), 2), "c_delivery_cnt": 1},
            )
            done.append((w, d))

    def stock_level(self, p, done):
        w, d = p["w"], p["d"]
        district = {"d_w_id": w, "d_id": d}
        nxt = self.must(self.where("district", district, ["d_next_o_id"]), "district", district)["d_next_o_id"]
        self.low_stock(w, d, nxt - 20, nxt, p["threshold"])


def _keyed(table, eq):
    """True when `eq` is the whole primary key of `table`: one row, addressed by it."""
    pk = tpcc.PRIMARY_KEYS[table]
    return bool(pk) and set(eq) == set(pk)


class MongoSession(DocSession):
    def where(self, table, eq, cols, order=None, desc=False, limit=None):
        cur = self.eng.handles[table].find(eq, {"_id": 0, **{c: 1 for c in cols}}, session=self.eng.sess)
        if order:
            cur = cur.sort(order, -1 if desc else 1)
        if limit:
            cur = cur.limit(limit)
        return list(cur)

    def change(self, table, eq, sets=None, incs=None):
        update = {k: v for k, v in (("$set", sets), ("$inc", incs)) if v}
        coll = self.eng.handles[table]
        (coll.update_one if _keyed(table, eq) else coll.update_many)(eq, update, session=self.eng.sess)

    def put(self, table, row):
        self.eng.handles[table].insert_one(dict(row), session=self.eng.sess)

    def drop(self, table, key):
        self.eng.handles[table].delete_one(key, session=self.eng.sess)

    def total(self, table, eq, col):
        pipeline = [{"$match": eq}, {"$group": {"_id": None, "s": {"$sum": f"${col}"}}}]
        got = next(iter(self.eng.handles[table].aggregate(pipeline, session=self.eng.sess)), None)
        return got["s"] if got else None

    def low_stock(self, w, d, low, high, threshold):
        pipeline = [
            {"$match": {"ol_w_id": w, "ol_d_id": d, "ol_o_id": {"$gte": low, "$lt": high}}},
            {"$group": {"_id": "$ol_i_id"}},
            {"$lookup": {"from": "stock", "localField": "_id", "foreignField": "s_i_id",
                         "pipeline": [{"$match": {"s_w_id": w, "s_quantity": {"$lt": threshold}}}], "as": "s"}},
            {"$match": {"s": {"$ne": []}}},
            {"$count": "n"},
        ]  # fmt: skip
        got = next(iter(self.eng.handles["order_line"].aggregate(pipeline, session=self.eng.sess)), None)
        return got["n"] if got else 0


class ArangoSession(DocSession):
    @staticmethod
    def _filter(table, eq):
        """(the FILTER clause, its bound values); a single-column primary key is `_key`."""
        pk = tpcc.PRIMARY_KEYS[table]
        if len(pk) == 1 and set(eq) == set(pk):
            return "FILTER d._key == @key", {"key": str(eq[pk[0]])}
        return ("FILTER " + " AND ".join(f"d.{c} == @{c}" for c in eq), dict(eq)) if eq else ("", {})

    def where(self, table, eq, cols, order=None, desc=False, limit=None):
        flt, bind = self._filter(table, eq)
        # AQL compares strings by the server's locale; the hexadecimal form of a string sorts as its bytes
        by = f"TO_HEX(d.{order})" if order == "c_first" else f"d.{order}"
        sort = f" SORT {by}{' DESC' if desc else ''}" if order else ""
        lim = f" LIMIT {int(limit)}" if limit else ""
        keep = "{" + ", ".join(f"{c}: d.{c}" for c in cols) + "}"
        return self.eng.aql(f"FOR d IN {table} {flt}{sort}{lim} RETURN {keep}", **bind)

    def change(self, table, eq, sets=None, incs=None):
        flt, bind = self._filter(table, eq)
        parts = [f"{c}: @set_{c}" for c in sets or {}] + [f"{c}: d.{c} + @inc_{c}" for c in incs or {}]
        bind.update({f"set_{c}": v for c, v in (sets or {}).items()})
        bind.update({f"inc_{c}": v for c, v in (incs or {}).items()})
        self.eng.aql(f"FOR d IN {table} {flt} UPDATE d WITH {{{', '.join(parts)}}} IN {table}", **bind)

    def put(self, table, row):
        self.eng.op_insert(table, [row])

    def drop(self, table, key):
        flt, bind = self._filter(table, key)
        self.eng.aql(f"FOR d IN {table} {flt} REMOVE d IN {table}", **bind)

    def total(self, table, eq, col):
        flt, bind = self._filter(table, eq)
        return self.eng.aql(f"FOR d IN {table} {flt} COLLECT AGGREGATE s = SUM(d.{col}) RETURN s", **bind)[0]

    def low_stock(self, w, d, low, high, threshold):
        return self.eng.aql(
            "RETURN LENGTH(FOR i IN UNIQUE(FOR l IN order_line FILTER l.ol_w_id == @w AND l.ol_d_id == @d AND l.ol_o_id >= @low AND l.ol_o_id < @high RETURN l.ol_i_id) "
            "FOR s IN stock FILTER s.s_w_id == @w AND s.s_i_id == i AND s.s_quantity < @threshold RETURN 1)",
            w=w, d=d, low=low, high=high, threshold=threshold,
        )[0]  # fmt: skip


LOW_STOCK_SURQL = (
    "count((SELECT VALUE s_i_id FROM array::distinct((SELECT VALUE ol_i_id FROM order_line WHERE ol_w_id = $w AND ol_d_id = $d AND ol_o_id >= $low AND ol_o_id < $high))"
    ".map(|$i| type::record('stock', [$w, $i])) WHERE s_quantity < $threshold))"
)


class SurrealSession(DocSession):
    def _q(self, sql, vars):
        on = getattr(self.eng, "txn", None) or self.eng.cx
        # `o_carrier_id` and `ol_delivery_d` can come back as the client's `Null`; no transaction uses their values, so nothing is converted here
        return on.query(sql, vars).execute()[-1]

    def rows(self, table, cols, eq):
        """For the check, after the clock: the client's `Null` as None, as the check compares it."""
        import surreal_common

        return [tuple(surreal_common.unnull(x) for x in r) for r in super().rows(table, cols, eq)]

    @staticmethod
    def _target(table, eq):
        """(what a statement is on, its WHERE clause, its variables): the record id where `eq` is the whole primary key."""
        if _keyed(table, eq):
            pk = tpcc.PRIMARY_KEYS[table]
            return f"type::record('{table}', $key)", "", {"key": eq[pk[0]] if len(pk) == 1 else [eq[c] for c in pk]}
        return table, (" WHERE " + " AND ".join(f"{c} = ${c}" for c in eq)) if eq else "", dict(eq)

    def where(self, table, eq, cols, order=None, desc=False, limit=None):
        target, clause, vars = self._target(table, eq)
        sort = f" ORDER BY {order}{' DESC' if desc else ''}" if order else ""
        lim = f" LIMIT {int(limit)}" if limit else ""
        return self._q(f"SELECT {', '.join(cols)} FROM {target}{clause}{sort}{lim}", vars)

    def change(self, table, eq, sets=None, incs=None):
        target, clause, vars = self._target(table, eq)
        parts = [f"{c} = $set_{c}" for c in sets or {}] + [f"{c} += $inc_{c}" for c in incs or {}]
        vars.update({f"set_{c}": v for c, v in (sets or {}).items()})
        vars.update({f"inc_{c}": v for c, v in (incs or {}).items()})
        self._q(f"UPDATE {target} SET {', '.join(parts)}{clause} RETURN NONE", vars)

    def put(self, table, row):
        pk = tpcc.PRIMARY_KEYS[table]
        if pk:
            row = {**row, "id": row[pk[0]] if len(pk) == 1 else [row[c] for c in pk]}
        self._q(f"INSERT INTO {table} $doc RETURN NONE", {"doc": row})

    def drop(self, table, key):
        target, clause, vars = self._target(table, key)
        self._q(f"DELETE {target}{clause} RETURN NONE", vars)

    def total(self, table, eq, col):
        target, clause, vars = self._target(table, eq)
        return self._q(f"RETURN math::sum((SELECT VALUE {col} FROM {target}{clause}))", vars)

    def low_stock(self, w, d, low, high, threshold):
        return self._q(f"RETURN {LOW_STOCK_SURQL}", {"w": w, "d": d, "low": low, "high": high, "threshold": threshold})


class SurrealScriptSession(SurrealSession):
    """The five transactions for the embedded SurrealDB: the same steps as `DocSession`'s, written as one query each, with the reads in `LET`.
    No read comes back to the client, so an empty one is not a `WrongAnswer` here: the consistency check after the run finds what it wrote."""

    def _block(self, statements, vars):
        """Send one BEGIN..COMMIT query and return the results of its statements. A statement that failed cancels the block."""
        from table_engine_surrealdb import _block_errors

        resp = self.eng.cx.query_raw(
            "BEGIN TRANSACTION;\n" + "".join(s + ";\n" for s in statements) + "COMMIT TRANSACTION;", vars
        )
        errs = _block_errors(resp)
        if errs:
            if any("tpcc unused item" in t for _, t in errs):
                raise tpcc.Unused
            raise RuntimeError("SurrealDB transaction block failed: " + "; ".join(f"{k}: {t}" for k, t in errs)[:400])
        return [r.get("result") for r in resp["result"]]

    @staticmethod
    def _pick(p, w, d, vars):
        """The statements that set `$c`, the customer of the transaction (Clause 2.5.2.2), from the variables `$<w>` and `$<d>`."""
        if "c_id" in p:
            vars["c"] = p["c_id"]
            return []
        vars["last"] = p["c_last"]
        return [
            f"LET $names = (SELECT c_id, c_first FROM customer WHERE c_w_id = ${w} AND c_d_id = ${d} AND c_last = $last ORDER BY c_first)",
            "LET $c = $names[math::floor((array::len($names) - 1) / 2)].c_id",
        ]

    def new_order(self, p, done):
        w, d = p["w"], p["d"]
        vars = {"w": w, "d": d, "c": p["c_id"], "stamp": self.stamp, "cnt": len(p["lines"]),
                "local": int(all(s == w for _, s, _ in p["lines"]))}  # fmt: skip
        district = "type::record('district', [$w, $d])"
        out = [
            "SELECT w_tax FROM type::record('warehouse', $w)",
            f"UPDATE {district} SET d_next_o_id += 1 RETURN NONE",
            f"LET $district = (SELECT d_next_o_id, d_tax FROM {district})[0]",
            "LET $o = $district.d_next_o_id - 1",
            "SELECT c_discount, c_last, c_credit FROM type::record('customer', [$w, $d, $c])",
            "INSERT INTO orders {id: [$w, $d, $o], o_id: $o, o_d_id: $d, o_w_id: $w, o_c_id: $c, o_entry_d: $stamp, o_carrier_id: NULL, o_ol_cnt: $cnt, o_all_local: $local} RETURN NONE",
            "INSERT INTO new_order {id: [$w, $d, $o], no_o_id: $o, no_d_id: $d, no_w_id: $w} RETURN NONE",
        ]
        for n, (item, supply, qty) in enumerate(p["lines"], 1):
            vars.update({f"item{n}": item, f"sup{n}": supply, f"qty{n}": qty, f"remote{n}": int(supply != w)})
            stock = f"type::record('stock', [$sup{n}, $item{n}])"
            out += [
                f"LET $i{n} = (SELECT i_price, i_name, i_data FROM type::record('item', $item{n}))[0]",
                f"IF $i{n} = NONE {{ THROW 'tpcc unused item' }}",
                f"LET $s{n} = (SELECT s_quantity, s_dist_{d:02d} AS dist, s_data FROM {stock})[0]",
                f"UPDATE {stock} SET s_quantity = IF $s{n}.s_quantity >= $qty{n} + 10 {{ $s{n}.s_quantity - $qty{n} }} ELSE {{ $s{n}.s_quantity - $qty{n} + 91 }}, "
                f"s_ytd += $qty{n}, s_order_cnt += 1, s_remote_cnt += $remote{n} RETURN NONE",
                f"INSERT INTO order_line {{id: [$w, $d, $o, {n}], ol_o_id: $o, ol_d_id: $d, ol_w_id: $w, ol_number: {n}, ol_i_id: $item{n}, ol_supply_w_id: $sup{n}, "
                f"ol_delivery_d: NULL, ol_quantity: $qty{n}, ol_amount: $qty{n} * $i{n}.i_price, ol_dist_info: $s{n}.dist}} RETURN NONE",
            ]
        self._block(out, vars)

    def payment(self, p, done):
        vars = {
            "w": p["w"],
            "d": p["d"],
            "cw": p["c_w"],
            "cd": p["c_d"],
            "amount": self.money(p["amount"]),
            "amount_text": f"{p['amount']:.2f}",
            "stamp": self.stamp,
        }
        warehouse, district = "type::record('warehouse', $w)", "type::record('district', [$w, $d])"
        customer = "type::record('customer', [$cw, $cd, $c])"
        out = [
            f"UPDATE {warehouse} SET w_ytd += $amount RETURN NONE",
            f"LET $warehouse = (SELECT w_name, w_street_1, w_street_2, w_city, w_state, w_zip FROM {warehouse})[0]",
            f"UPDATE {district} SET d_ytd += $amount RETURN NONE",
            f"LET $district = (SELECT d_name, d_street_1, d_street_2, d_city, d_state, d_zip FROM {district})[0]",
            *self._pick(p, "cw", "cd", vars),
            f"UPDATE {customer} SET c_balance -= $amount, c_ytd_payment += $amount, c_payment_cnt += 1 RETURN NONE",
            f"LET $customer = (SELECT c_credit, c_first, c_middle, c_last, c_balance FROM {customer})[0]",
            f"IF $customer.c_credit = 'BC' {{ UPDATE {customer} SET c_data = string::slice(string::concat($c, ' ', $cd, ' ', $cw, ' ', $d, ' ', $w, ' ', $amount_text, ' ', c_data), 0, 500) RETURN NONE }}",
            "INSERT INTO history {h_c_id: $c, h_c_d_id: $cd, h_c_w_id: $cw, h_d_id: $d, h_w_id: $w, h_date: $stamp, h_amount: $amount, "
            "h_data: string::concat($warehouse.w_name, '    ', $district.d_name)} RETURN NONE",
        ]
        self._block(out, vars)

    def order_status(self, p, done):
        vars = {"w": p["w"], "d": p["d"]}
        out = [
            *self._pick(p, "w", "d", vars),
            "SELECT c_balance, c_first, c_middle, c_last FROM type::record('customer', [$w, $d, $c])",
            "LET $last = (SELECT o_id, o_entry_d, o_carrier_id FROM orders WHERE o_w_id = $w AND o_d_id = $d AND o_c_id = $c ORDER BY o_id DESC LIMIT 1)[0]",
            "SELECT ol_i_id, ol_supply_w_id, ol_quantity, ol_amount, ol_delivery_d FROM order_line WHERE ol_w_id = $w AND ol_d_id = $d AND ol_o_id = $last.o_id",
        ]
        self._block(out, vars)

    def delivery(self, p, done):
        w = p["w"]
        out = []
        for d in range(1, DISTRICTS + 1):
            lines = f"order_line WHERE ol_w_id = $w AND ol_d_id = {d} AND ol_o_id = $o{d}"
            order = f"type::record('orders', [$w, {d}, $o{d}])"
            out += [
                f"LET $o{d} = (SELECT no_o_id FROM new_order WHERE no_w_id = $w AND no_d_id = {d} ORDER BY no_o_id LIMIT 1)[0].no_o_id",
                f"IF $o{d} != NONE {{ DELETE type::record('new_order', [$w, {d}, $o{d}]) RETURN NONE; "
                f"LET $c = (SELECT VALUE o_c_id FROM {order})[0]; "
                f"UPDATE {order} SET o_carrier_id = $carrier RETURN NONE; "
                f"UPDATE order_line SET ol_delivery_d = $stamp WHERE ol_w_id = $w AND ol_d_id = {d} AND ol_o_id = $o{d} RETURN NONE; "
                f"LET $total = math::sum((SELECT VALUE ol_amount FROM {lines})); "
                f"UPDATE type::record('customer', [$w, {d}, $c]) SET c_balance += $total, c_delivery_cnt += 1 RETURN NONE; }}",
            ]
        out.append("[" + ", ".join(f"$o{d} != NONE" for d in range(1, DISTRICTS + 1)) + "]")
        results = self._block(out, {"w": w, "carrier": p["carrier"], "stamp": self.stamp})
        delivered = next(r for r in reversed(results) if isinstance(r, list) and len(r) == DISTRICTS)
        done.extend((w, d) for d, was in enumerate(delivered, 1) if was)

    def stock_level(self, p, done):
        w, d = p["w"], p["d"]
        out = [
            "LET $high = (SELECT VALUE d_next_o_id FROM type::record('district', [$w, $d]))[0]",
            "LET $low = $high - 20",
            LOW_STOCK_SURQL,
        ]
        self._block(out, {"w": w, "d": d, "threshold": p["threshold"]})


ENGINES = {
    "mongodb": (Mongo, MongoSession),
    "arangodb": (Arango, ArangoSession),
    "surrealdb": (Surreal, SurrealSession),
    "surrealdb_embedded": (SurrealScripts, SurrealScriptSession),
}
