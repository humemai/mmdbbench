"""The write cells of graph OLTP (humemai/mmdbbench#896): add, upsert, change and delete nodes and relationships, one transaction per operation.

The operations are drawn here from the five tables of the data root (seeded, the same list for every engine), and the oracle applies them to a graph in
dictionaries, so the expected state is computed from the files and never from an engine. The shapes of the inserts and deletes are those of LDBC SNB
Interactive v2 (specification chapter 5: INS 6 add post, INS 1 add person, DEL 8 remove friendship, DEL 1 remove person), cut to the lane's five tables.
No cell here is an LDBC operation and no figure of this kit is an LDBC result.

Each engine class states the five operations in its vendor's documented form (`w_add`, `w_upsert`, `w_update`, `w_unfriend`, `w_delete`) and three
reads for the check (`r_person`, `r_edge`, `r_message`). A class without `w_add` has no write cells. `CypherWrites` holds the one openCypher text of the
Cypher engines.
"""

import os
import random
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
for p_ in (HERE, TL, os.path.dirname(HERE)):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import graph_data as data  # noqa: E402
import client_runner  # noqa: E402
import memory_peak  # noqa: E402
import table_cells as tcells  # noqa: E402

# id, name, logical definition, shape, engine method
CELLS = [
    (
        "G10",
        "add a message with its relationships",
        "one new message node, the relationship to its creator and one to each of 1 to 3 tags",
        "in the shape of Interactive v2 INS 6 (add post)",
        "w_add",
    ),
    (
        "G11",
        "add or update a person",
        "the documented upsert of a person by id; every person arrives twice, the second time with another city, and there is never a duplicate",
        "the person of Interactive v2 INS 1 (add person), sent twice",
        "w_upsert",
    ),
    (
        "G12",
        "change a person and a friendship",
        "a new city for a person and a new date on one of its friendships (both stored directions)",
        "designed (Interactive v2 changes no property)",
        "w_update",
    ),
    (
        "G13",
        "remove a friendship",
        "delete the friendship of two persons, both stored directions",
        "in the shape of Interactive v2 DEL 8 (remove friendship)",
        "w_unfriend",
    ),
    (
        "G14",
        "remove a person",
        "delete a person, its friendships, the messages it created and their relationships",
        "in the shape of Interactive v2 DEL 1 (remove person)",
        "w_delete",
    ),
]
BY_ID = {c[0]: dict(zip(("id", "name", "logical", "suite", "method"), c)) for c in CELLS}
IDS = [c[0] for c in CELLS]
CHECK_WORKLOAD = "G12"  # the smallest write, the one `strict` check cell of the lane
QUALIFY_OPS = 3  # operations of the untimed trial of each write cell
OP_SEED = data.PARAM_SEED + 1  # its own generator: the bindings of the read cells stay as they were
COUNTED = ("person", "knows", "message", "tag", "has_tag")
# The cells whose operation can be sent again as another honest one (a new id, or another value): with several clients they fill the window. A delete cannot.
REPEATABLE = ("G10", "G11", "G12")


class FreshIds:
    """The versions of one insert for `client_runner`'s `variants`, made when they are sent and never held: version r is the operation with its id moved up by r
    strides, as the argument list (*head, op)."""

    def __init__(self, head, op, field, stride):
        self.head, self.op, self.field, self.stride = head, op, field, stride

    def __len__(self):
        return sys.maxsize

    def __getitem__(self, r):
        return (*self.head, {**self.op, self.field: self.op[self.field] + r * self.stride})


# ---------------------------------------------------------------- the operations and the oracle


class State:
    """The graph of the tables in dictionaries, changed by the operations in order; `apply` returns what the database must hold after one of them."""

    def __init__(self, tables):
        self.person = {i: (f, c) for i, f, c in tables["person"]}
        self.knows = {(a, b): s for a, b, s in tables["knows"]}
        self.adj = {}
        for a, b in self.knows:
            self.adj.setdefault(a, set()).add(b)
        self.tags_of = {m: set() for m, _ in tables["message"]}
        for m, t in tables["has_tag"]:
            self.tags_of[m].add(t)
        self.creator = dict(tables["message"])
        self.by_creator = {}
        for m, c in tables["message"]:
            self.by_creator.setdefault(c, set()).add(m)

    def _person(self, p):
        return ["person", [p], [list(self.person[p])] if p in self.person else []]

    def _edge(self, a, b):
        return ["edge", [a, b], [self.knows[(a, b)]] if (a, b) in self.knows else []]

    def _message(self, m):
        if m not in self.creator:
            return ["message", [m], [0, [], []]]
        return ["message", [m], [1, [self.creator[m]], sorted(self.tags_of[m])]]

    def _unlink(self, a, b):
        if self.knows.pop((a, b), None) is None:
            return 0
        self.adj[a].discard(b)
        return 1

    def apply(self, qid, op):
        """{"delta": [change of each count of `COUNTED`], "reads": [[read, args, expected]]}."""
        d = dict.fromkeys(COUNTED, 0)
        if qid == "G10":
            m, c, tags = op["m"], op["creator"], op["tags"]
            self.creator[m], self.tags_of[m] = c, set(tags)
            self.by_creator.setdefault(c, set()).add(m)
            d["message"], d["has_tag"] = 1, len(set(tags))
            reads = [self._message(m)]
        elif qid == "G11":
            p = op["id"]
            d["person"] = 0 if p in self.person else 1
            self.person[p] = (op["first_name"], op["city"])
            reads = [self._person(p)]
        elif qid == "G12":
            a, b = op["a"], op["b"]
            self.person[a] = (self.person[a][0], op["city"])
            self.knows[(a, b)] = self.knows[(b, a)] = op["since"]
            reads = [self._person(a), self._edge(a, b), self._edge(b, a)]
        elif qid == "G13":
            a, b = op["a"], op["b"]
            d["knows"] = -(self._unlink(a, b) + self._unlink(b, a))
            reads = [self._edge(a, b), self._edge(b, a), self._person(a), self._person(b)]
        elif qid == "G14":
            p = op["p"]
            friends = sorted(self.adj.get(p, ()))
            msgs = sorted(self.by_creator.pop(p, ()))
            d["person"] = -1
            d["knows"] = -sum(self._unlink(p, f) + self._unlink(f, p) for f in friends)
            d["message"] = -len(msgs)
            d["has_tag"] = -sum(len(self.tags_of.pop(m)) for m in msgs)
            for m in msgs:
                del self.creator[m]
            del self.person[p]
            reads = [self._person(p)] + [self._message(m) for m in msgs[:2]]
            for f in friends[:1]:
                reads += [self._edge(p, f), self._edge(f, p), self._person(f)]
        else:
            raise KeyError(qid)
        return {"delta": [d[t] for t in COUNTED], "reads": reads}


def draw(tables, k):
    """({cell: [operation]}, {cell: [expected]}): `k` operations per cell (as many as the data has, when fewer), each cell on the loaded state."""
    rnd = random.Random(OP_SEED)
    persons = sorted(p for p, _, _ in tables["person"])
    names = sorted({f for _, f, _ in tables["person"]})
    cities = sorted({c for _, _, c in tables["person"]})
    tags = sorted(t for (t,) in tables["tag"])
    base = State(tables)
    with_friends = sorted(p for p in persons if base.adj.get(p))
    pairs = sorted((a, b) for a, b in base.knows if a < b)
    max_p, max_m = max(persons), max((m for m, _ in tables["message"]), default=0)

    def other_city(c):
        return rnd.choice([x for x in cities if x != c] or [c])

    ops = {
        "G10": [
            {
                "m": max_m + 1 + i,
                "creator": rnd.choice(persons),
                "tags": sorted(rnd.sample(tags, rnd.randint(1, min(3, len(tags))))),
            }
            for i in range(k)
        ],
        "G11": [],
        "G12": [],
        "G13": [{"a": a, "b": b} for a, b in rnd.sample(pairs, min(k, len(pairs)))],
        "G14": [{"p": p} for p in rnd.sample(with_friends, min(k, len(with_friends)))],
    }
    # a tiny stand-in still has a pair for each client of the largest count after the warm-up (`run_write_clients`)
    k_pairs = max(k, 2 * max(client_runner.CLIENT_COUNTS))
    for i in range((k_pairs + 1) // 2):  # the same person twice in a row: the first creates it, the second updates it
        p, first, city = max_p + 1 + i, rnd.choice(names), rnd.choice(cities)
        ops["G11"] += [
            {"id": p, "first_name": first, "city": city},
            {"id": p, "first_name": first, "city": other_city(city)},
        ]
    ops["G11"] = ops["G11"][:k_pairs]
    for a in rnd.sample(with_friends, min(k, len(with_friends))):
        b = rnd.choice(sorted(base.adj[a]))
        ops["G12"].append({"a": a, "b": b, "city": other_city(base.person[a][1]), "since": base.knows[(a, b)] + 10000})
    was = [(base.person[o["a"]][1], base.knows[(o["a"], o["b"])]) for o in ops["G12"]]
    golden = {}
    for q in IDS:
        state = State(tables)
        golden[q] = [state.apply(q, op) for op in ops[q]]
    for e, op, (city, since) in zip(golden["G12"], ops["G12"], was):
        # the second version a client sends: a date and, where the data has a third city, a city that are neither the loaded nor the first ones
        other = next((c for c in cities if c not in (city, op["city"])), city)
        e["then"] = [other, since + 20000]
    _edges(base, golden["G14"], ops["G14"])
    return ops, golden


def _edges(base, entries, ops):
    """The directed friendships of the loaded state that go with each removed person."""
    for e, op in zip(entries, ops):
        p = op["p"]
        e["edges"] = [list(x) for f in sorted(base.adj[p]) for x in ((p, f), (f, p)) if x in base.knows]


def draw_deletes(tables, ops):
    """({cell: [operation]}, {cell: [expected]}) of the delete cells with several clients. A delete cannot be sent again, so the list is as long as the data allows:
    the one-client operations first, then every other friendship (`G13`) and every other person with a friend (`G14`), in a seeded order."""
    rnd = random.Random(OP_SEED + 1)
    base = State(tables)
    longer = {}
    for q, every in (
        ("G13", [{"a": a, "b": b} for a, b in sorted(base.knows) if a < b]),
        ("G14", [{"p": p} for p, _, _ in sorted(tables["person"]) if base.adj.get(p)]),
    ):
        taken = {tuple(o.values()) for o in ops[q]}
        rest = [o for o in every if tuple(o.values()) not in taken]
        rnd.shuffle(rest)
        longer[q] = ops[q] + rest
    golden = {}
    for q, sent in longer.items():
        state = State(tables)
        golden[q] = [state.apply(q, op) for op in sent]
    _edges(base, golden["G14"], longer["G14"])
    return longer, golden


def check(eng, expected, before):
    """(ok, note): the counts and the reads of the operations that ran (a prefix of the list), taken after the clock. A later read of the same thing wins."""
    want = [before[t] + sum(e["delta"][i] for e in expected) for i, t in enumerate(COUNTED)]
    have = eng.counts()
    got = [have[t] for t in COUNTED]
    if got != want:
        return False, f"counts {dict(zip(COUNTED, got))}, expected {dict(zip(COUNTED, want))}"
    last = {}
    for e in expected:
        for read, args, exp in e["reads"]:
            last[(read, tuple(args))] = exp
    bad = []
    for (read, args), exp in last.items():
        r = getattr(eng, "r_" + read)(*args)
        if read == "person":
            r = [[str(f), int(c)] for f, c in r]
        elif read == "edge":
            r = sorted(int(x) for x in r)
        else:
            r = [int(r[0]), sorted(int(x) for x in r[1]), sorted(int(x) for x in r[2])]
        if r != exp:
            bad.append(f"{read}{list(args)} is {r}, expected {exp}")
    return not bad, (f"{len(bad)} of {len(last)} reads differ, first {bad[0]}" if bad else "")


# ---------------------------------------------------------------- one timed run, and the untimed trial


def run_write(eng, cell, params, golden, row, cap_s, clock=time.perf_counter):
    """One write cell on a fresh copy of the store: the warm-up operations, then the timed ones (one transaction each), then the check of the state."""
    q = cell["workload"]
    ops, method = params[q], getattr(eng, BY_ID[q]["method"])
    n_warm = params["warm"][q]

    def one(op):
        with tcells.capped_op(cap_s):
            t0 = clock()
            method(op)
            return clock() - t0

    done, cold_s = 0, None
    while done < n_warm:
        dt = one(ops[done])
        cold_s = dt if done == 0 else cold_s
        done += 1
    warm_done = done  # the operations run are always a prefix of the list: the expected state follows them in order
    times, spent = [], 0.0
    available = len(ops) - n_warm
    memory_peak.window_mark("start")
    while len(times) < available:
        dt = one(ops[done])
        cold_s = dt if cold_s is None else cold_s
        times.append(dt * 1000)
        spent += dt
        done += 1
    memory_peak.window_mark("end", len(times))  # timed operations only: warm-up and state check are outside
    ok, note = check(eng, golden[q][:done], params["counts_before"])
    ordered = sorted(times)
    median = statistics.median(times)
    row.update(
        {
            "ops": len(times),
            "iters": len(times),
            "warm_ops": warm_done,
            "bindings_available": available,
            "cold_ms": cold_s * 1000,
            "median_ms": median,
            **client_runner.tail_fields(ordered),
            "min_ms": ordered[0],
            "max_ms": ordered[-1],
            "total_s": spent,
            "ops_per_s": len(times) / spent if spent > 0 else None,
            "answer_ok": ok,
            "answer_cold_ok": ok,
            "answer_note": note,
            "metrics": {"median_ms": median},
        }
    )
    return row


def paired(ops, clients):
    """G11's operations (the same person twice in a row) in an order that deals both of a pair to one client, so that its second write comes after its first and
    the final state is known. Every client gets the same number of pairs; what is left over is not sent."""
    pairs = [ops[i : i + 2] for i in range(0, len(ops) - 1, 2)]
    return [pairs[r * clients + t][h] for r in range(len(pairs) // clients) for h in (0, 1) for t in range(clients)]


def acknowledged(qid, entries):
    """The expected changes and reads of the operations that were acknowledged, from their prepared entries, in the order of the list. Only `G14` depends on which
    other operations ran: two removed friends share their friendship, so it is counted once."""
    if qid != "G14":
        return entries
    gone, out, k = set(), [], COUNTED.index("knows")
    for e in entries:
        mine = {tuple(x) for x in e["edges"]} - gone
        gone |= mine
        delta = list(e["delta"])
        delta[k] = -len(mine)
        out.append({**e, "delta": delta})
    return out


def withhold(row, timed, clients):
    """No throughput for a count of clients that the operations could not all keep busy: some of them had nothing to send."""
    if timed >= clients:
        return
    row["metrics"] = {}
    row.pop("ops_per_s", None)
    row["too_few_ops"] = f"{timed} timed operations for {clients} clients"


def run_write_clients(eng, cell, params, golden, row, on_cap):
    """One write cell with several clients on a fresh copy of the store, dealt to the clients. An insert or a change (`REPEATABLE`) is sent again as a new version
    at each round, so the window of `client_runner` is filled; a delete is sent once, from the longer list of `draw_deletes`, and the window also ends when that is
    used up. The state is then compared with the loaded one changed by exactly the operations that were acknowledged."""
    q, clients = client_runner.split(cell["workload"])
    repeat = q in REPEATABLE
    old = (
        any("then" not in e for e in golden[q])
        if q == "G12"
        else q not in REPEATABLE and "client_deletes" not in params
    )
    if old:
        raise RuntimeError("these write operations were prepared by an older harness: run prepare again")
    source = (params, golden) if repeat else (params["client_deletes"], golden["client_deletes"])
    items, n_warm = list(zip(source[0][q], source[1][q])), params["warm"][q]
    versions = _versions(q, items)  # one stride for what is sent and what is read back, whatever is left out below
    if q == "G12":  # two operations on one friendship, from two clients, would leave its date to the order between them
        seen = set()
        items = [(o, e) for o, e in items if not ((k := frozenset((o["a"], o["b"]))) in seen or seen.add(k))]
        n_warm = min(n_warm, len(items) - 1)
    if q == "G11":
        n_warm -= n_warm % (2 * clients)  # the warm-up takes whole rounds of pairs, and what is left of it is timed
        warm, timed = paired(items[:n_warm], clients), paired(items[n_warm:], clients)
    else:
        warm, timed = items[:n_warm], items[n_warm:]
    if not timed:
        raise RuntimeError(f"{q} has no operation for {clients} clients")
    mode, opener = client_runner.form_opener(eng, "graph_engines", BY_ID[q]["method"], q, True)
    client_runner.announce(row, clients, mode)
    try:
        many = client_runner.run(
            opener,
            [versions(o, e) for o, e in warm],
            [versions(o, e) for o, e in timed],
            mode,
            cap=True,
            clients=clients,
            variants=repeat,
            warm_rounds=repeat,
            one_pass=False,
            once=not repeat,
        )
    except tcells.OpOverCap:
        if on_cap:
            on_cap(time.perf_counter())
        raise
    if repeat:
        expected = _repeated(q, versions, warm, many["warm_runs"], timed, many["runs"])
    else:
        acked = [e for _, e in warm] + [e for (_, e), n in zip(timed, many["runs"]) if n]
        expected = acknowledged(q, acked)
    ok, note = check(eng, expected, params["counts_before"])
    row.update(
        {
            "warm_ops": many["warm_ops"],
            "bindings_available": len(timed),
            "ops_used_up": not repeat and many["ops"] == len(timed),
            **client_runner.row_fields(many, mode, eng.klass == "in-process", ok, note),
        }
    )
    withhold(row, len(timed), clients)
    return row


def _versions(q, items):
    """What the clients send for one (operation, expected): the argument list, or for a repeated cell its versions."""
    if q in ("G10", "G11"):
        field = "m" if q == "G10" else "id"
        stride = len(
            {o[field] for o, _ in items}
        )  # the ids of the list are consecutive: a stride per round keeps them new
        return lambda o, e: FreshIds((), o, field, stride)
    if q == "G12":  # two changes in turn, both unlike the loaded record
        return lambda o, e: ((o,), ({**o, "city": e["then"][0], "since": e["then"][1]},))
    return lambda o, e: (o,)


def _repeated(q, versions, warm, warm_runs, timed, runs):
    """The expected state of a repeated cell as `check` takes it. The counts follow from how often each operation ran; the reads are those of the first and of the
    last version of each one (the counts cover the versions between), in the order they ran, so that a later write of the same thing wins."""
    delta, reads = [0] * len(COUNTED), []
    for phase, (listed, counts) in enumerate(((warm, warm_runs), (timed, runs))):
        for i, ((op, e), n) in enumerate(zip(listed, counts)):
            if not n:
                continue
            delta = [d + n * x for d, x in zip(delta, e["delta"])]
            for r in {0, n - 1}:
                v = versions(op, e)
                sent = v[r % len(v)][0]
                if q == "G10":
                    found = [["message", [sent["m"]], e["reads"][0][2]]]
                elif q == "G11":
                    found = [["person", [sent["id"]], [[sent["first_name"], sent["city"]]]]]
                else:
                    a, b = sent["a"], sent["b"]
                    found = [["person", [a], [[e["reads"][0][2][0][0], sent["city"]]]]]
                    found += [["edge", [x, y], [sent["since"]]] for x, y in ((a, b), (b, a))]
                reads.append(((phase, r, i), found))
    return [{"delta": delta, "reads": [x for _, found in sorted(reads) for x in found]}]


def trial(eng, q, params, golden, classify):
    """The untimed trial of one write cell on an opened writable copy: the first operations and the check. Returns the entry of the forms file."""
    try:
        n = min(QUALIFY_OPS, len(params[q]))
        for op in params[q][:n]:
            getattr(eng, BY_ID[q]["method"])(op)
        ok, note = check(eng, golden[q][:n], params["counts_before"])
    except NotImplementedError as e:
        return {"outcome": "cannot express", "error": str(e)[:400]}
    except Exception as e:  # noqa: BLE001 - a failure is a result
        kind = "cannot express" if classify(e) == "syntax" else "error"
        return {"outcome": kind, "error": f"{type(e).__name__}: {e}"[:500]}
    return {"form": "write", "outcome": "answered"} if ok else {"outcome": "wrong", "error": note}


# ---------------------------------------------------------------- the Cypher engines

CYPHER = {
    "w_add": (
        "MATCH (p:Person {id: $creator}) CREATE (m:Message {id: $m})-[:HAS_CREATOR]->(p) "
        "WITH m UNWIND $tags AS t MATCH (g:Tag {id: t}) CREATE (m)-[:HAS_TAG]->(g)"
    ),
    "w_upsert": (
        "MERGE (p:Person {id: $id}) ON CREATE SET p.first_name = $first_name, p.city = $city "
        "ON MATCH SET p.first_name = $first_name, p.city = $city"
    ),
    "w_update": (
        "MATCH (a:Person {id: $a})-[r:KNOWS]->(b:Person {id: $b}), (b)-[s:KNOWS]->(a) SET a.city = $city, r.since = $since, s.since = $since"
    ),
    "w_unfriend": "MATCH (a:Person {id: $a})-[r:KNOWS]->(b:Person {id: $b}), (b)-[s:KNOWS]->(a) DELETE r, s",
    "w_delete": "MATCH (p:Person {id: $p}) OPTIONAL MATCH (m:Message)-[:HAS_CREATOR]->(p) DETACH DELETE m, p",
}
CYPHER_READ = {
    "person": "MATCH (p:Person {id: $p}) RETURN p.first_name AS c0, p.city AS c1",
    "edge": "MATCH (:Person {id: $a})-[k:KNOWS]->(:Person {id: $b}) RETURN k.since AS c0",
    "nodes": "MATCH (m:Message {id: $m}) RETURN count(m) AS c0",
    "creator": "MATCH (:Message {id: $m})-[:HAS_CREATOR]->(p:Person) RETURN p.id AS c0",
    "tags": "MATCH (:Message {id: $m})-[:HAS_TAG]->(t:Tag) RETURN t.id AS c0",
}


class CypherWrites:
    """The write cells and their check for an engine that speaks openCypher. The class supplies `cy_write(text, params)` (one statement, its own
    transaction) and `cy_read(text, params)` (rows as tuples in column order)."""

    def w_add(self, op):
        self.cy_write(CYPHER["w_add"], op)

    def w_upsert(self, op):
        self.cy_write(CYPHER["w_upsert"], op)

    def w_update(self, op):
        self.cy_write(CYPHER["w_update"], op)

    def w_unfriend(self, op):
        self.cy_write(CYPHER["w_unfriend"], op)

    def w_delete(self, op):
        self.cy_write(CYPHER["w_delete"], op)

    def r_person(self, p):
        return self.cy_read(CYPHER_READ["person"], {"p": p})

    def r_edge(self, a, b):
        return [r[0] for r in self.cy_read(CYPHER_READ["edge"], {"a": a, "b": b})]

    def r_message(self, m):
        col = lambda name: [r[0] for r in self.cy_read(CYPHER_READ[name], {"m": m})]  # noqa: E731
        return col("nodes")[0], col("creator"), col("tags")
