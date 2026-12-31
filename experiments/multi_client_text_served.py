"""Stores of the shared text search pilot on SurrealDB and ArangoDB, with the lane's statements and one attempt each."""

from contextlib import contextmanager
from importlib.metadata import version
import sys

import multi_client as driver
import multi_client_surreal_document as surreal
import multi_client_text_reads as reads

data = reads.data
ARANGO_SDK = "8.4.0"

# The fixture has 200 documents. The lane's two-second index poll would dominate every fresh store.
sys.modules["table_engine_surrealdb"].INDEX_POLL_S = 0.05


def single_attempt(engine):
    """The lane retries a load statement after a conflict. Here every statement is sent once."""
    engine._q = lambda sql, vars=None: engine.cx.query(sql, vars).execute()[-1]
    # The served lane reads the sync setting from `docker logs`. The server start here verifies it.
    engine.durability_readback = lambda: {}
    return engine


def stored(document, docid):
    """One stored document as (id, (share, text)). Its token field must still match its text."""
    if document["docid"] != docid or document["tokens"] != data.token_text(document["contents"]):
        raise ValueError(f"stored fields disagree for {docid}")
    return docid, (document["share"], document["contents"])


class Surreal(reads.Session):
    def records(self):
        rows = self.engine._q("SELECT * FROM docs")
        for row in rows:
            if row["contents_edge"] != row["tokens"]:
                raise ValueError(f"prefix field differs for {row['docid']}")
        return [stored(row, row["id"].id) for row in rows]


class Arango(reads.Session):
    def records(self):
        # The view applies writes at its next commit. This is the lane's documented wait for it.
        self.engine.settle()
        return [stored(row, row["docid"]) for row in self.engine.aql("FOR d IN docs RETURN d")]


def load(engine, docs):
    engine._define_schema()
    engine.ingest_rows(engine.prepare_rows(docs, ""), "")
    engine.settle()
    if engine.count() != len(docs):
        raise ValueError("wrong load count")


def surreal_opener(root, backend, docs, queries, terms, forms, cell):
    def session(engine):
        return Surreal(single_attempt(engine), queries, terms, forms)

    def loader(engine, works):
        load(single_attempt(engine), works)

    def opened(*, create):
        return surreal.store(root, backend, session, docs, cell, create=create, engines=reads.ENGINES, loader=loader)

    return opened


def arango_opener(root, docs, queries, terms, forms, cell):
    if version("python-arango") != ARANGO_SDK:
        raise ValueError(f"unexpected python-arango: {version('python-arango')}")
    engine_class = reads.ENGINES["arangodb"]

    def engine(cx, db):
        client = engine_class(durability="bounded", mem_gb=cell.memory_mib / 1024)
        client.client, client.db = cx, db
        # The lane reads the sync settings over its own published port. The server start and connect() verify them.
        client.durability_readback = lambda: {}
        return client

    @contextmanager
    def opened(*, create):
        errors = []
        try:
            with driver.arango_database(root, create, errors, cell, engine_class.DBNAME) as open_db:

                @contextmanager
                def connect():
                    with open_db() as (cx, db):
                        client = engine(cx, db)
                        if db.version() != reads.VERSIONS["arangodb"]:
                            raise ValueError(f"unexpected ArangoDB version: {db.version()}")
                        if db.collection("docs").properties().get("sync") is not client._sync():
                            raise ValueError("unexpected ArangoDB waitForSync")
                        yield Arango(client, queries, terms, forms), id(cx)

                if create:
                    with open_db() as (cx, db):
                        load(engine(cx, db), docs)
                yield connect, {"version": reads.VERSIONS["arangodb"], "packages": {"python-arango": ARANGO_SDK}}
        except BaseException as exc:
            # A server that exits during a check explains the failed request. Keep both.
            for error in errors:
                exc.add_note(error)
            raise
        if errors:
            raise RuntimeError("; ".join(errors))

    return opened


def opener(root, backend, docs, queries, terms, forms, cell):
    if backend == "arangodb":
        return arango_opener(root, docs, queries, terms, forms, cell)
    return surreal_opener(root, backend, docs, queries, terms, forms, cell)
