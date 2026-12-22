"""The base class of the document-lane engines (the work table's name, bulk reading of the load files, the count, the presence of ids, and the prepare, normalize and read hooks).

It lives in its own module so that an engine file (`document_engine_arangodb.py`, `document_engine_mongodb.py`) can take it without importing the registry, which imports the engine files at its end.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
if TL not in sys.path:
    sys.path.insert(0, TL)

import document_data as data  # noqa: E402

IDS_CHUNK = 500


class DocBase:
    """What the four engines share: the work table's name, bulk reading of the load files, the count and the presence of ids."""

    FORMS = {}  # workload -> [method names in the order tried]; default [workload.lower()]
    SCAN_CELLS = set()  # cells that run as a scan on this engine (no index form for the predicate)
    TABLE = "works"

    def load_files(self, root):
        return data.files_of(root, "load")

    # Inputs are converted before the clock and answers are normalised after it, for every engine (humemai/mmdbbench#880). `prepare(wl, args)` reshapes the logical arguments of one operation
    # (document_cells.ARGS) as the harness needs them (a copy of the document, a record id, a `_key`, an escaped pattern, the nulls kept): the cell does it for every operation before the first
    # timed one, and the timed part is the call of the form on the prepared arguments. The rule is symmetric with the reads: encoding a document or a value into the text or wire form the
    # database takes (a JSON text, a script, BSON, CBOR) stays INSIDE the form for every engine, as the reply decoding does, so no engine gets that work free. `normalize(wl, answer)` turns the
    # engine's reply into the lane's comparable value (a record id into its key, the client's null into None) after the clock has stopped. A workload with no `prep_<wl>` method takes its
    # arguments as they are; the forms of one workload (a rewrite included) share the prepared arguments.
    def prepare(self, wl, args):
        fn = getattr(self, "prep_" + wl.lower(), None)
        return tuple(fn(*args)) if fn else tuple(args)

    def normalize(self, wl, answer):
        return answer

    def read(self, key):
        """One work as the lane compares it, for the untimed checks (the state after a write, the capability probes): prepared, called and normalised like the timed D01."""
        return self.normalize("D01", self.d01(*self.prepare("D01", (key,))))

    def index_plan(self):
        return []

    def present_ids(self, ids):
        out = []
        for i in range(0, len(ids), IDS_CHUNK):
            part = ids[i : i + IDS_CHUNK]
            out += [
                r[0]
                for r in self.fetch(
                    f"SELECT id FROM {self.TABLE} WHERE id IN ({', '.join([self.ph] * len(part))})", tuple(part)
                )
            ]
        return out

    def count(self):
        return int(self.fetch(f"SELECT count(*) FROM {self.TABLE}")[0][0])

    def cap_time_to_live(self, doc):
        raise NotImplementedError(
            "no built-in expiry (design 6.3, a run of a 20,000-work study on the pinned versions)"
        )

    def cap_text_search(self, doc):
        raise NotImplementedError("not run: built-in text search belongs to the text lane (design 3.4)")

    def cap_join_like(self, doc):
        self.query(f"SELECT count(*) FROM {self.TABLE} a JOIN {self.TABLE} b ON a.id = b.id")
        return f"SELECT count(*) FROM {self.TABLE} a JOIN {self.TABLE} b ON a.id = b.id"

    def cap_txn_rollback(self, doc):
        n = self.count()
        self.begin()
        self.exec(f"DELETE FROM {self.TABLE} WHERE id = {self.ph}", (doc["id"],))
        self.exec("ROLLBACK")
        if self.count() != n:
            raise RuntimeError("the delete survived the rollback")
        return "BEGIN; DELETE ...; ROLLBACK; the work is still there"

    def cap_replace_document(self, doc):
        new = dict(doc, title="replaced")
        self.replace_doc(doc["id"], new)
        if not data.equal(self.read(doc["id"]), new):
            raise RuntimeError("the replaced work differs from the input")
        return self.REPLACE_STMT
