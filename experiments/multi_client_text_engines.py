"""Stores of the shared text search pilot on the ArcadeDB deployments and Elasticsearch: the lane's statements, one attempt each."""

from contextlib import closing, contextmanager
from importlib.metadata import version
import os
from pathlib import Path
import shutil
import time

import arcade_pilot
import arcadedb_build
import multi_client_document_native as native
import multi_client_text_reads as reads
import time_limits
import vendor_memory

data = reads.data
EMBEDDED = ("arcadedb_embedded", "arcadedb_embedded_native")
ARCADE_SERVERS = ("arcadedb_server", "arcadedb_server_native")
ES = "elasticsearch"
ES_VERSION = "9.6.0"
ES_SDK = "9.6.2"
ES_HOME = Path("/usr/share/elasticsearch")


class Arcade(reads.Session):
    def records(self):
        rows = self.engine._rows(f"SELECT id, share, contents, tokens FROM docs LIMIT {len(self.queries) + 100000}")
        for row in rows:
            # The index is on the token property, so it must still match the text.
            if row["tokens"] != data.token_text(row["contents"]):
                raise ValueError(f"stored fields disagree for {row['id']}")
        return [(row["id"], (row["share"], row["contents"])) for row in rows]


class Elastic(reads.Session):
    def records(self):
        from elasticsearch import helpers

        # A write is searchable after the next refresh. Refresh, so that the check reads every committed write.
        self.engine.settle()
        hits = helpers.scan(self.engine.es, index="docs", query={"query": {"match_all": {}}})
        return [(h["_source"]["id"], (h["_source"]["share"], h["_source"]["contents"])) for h in hits]


def load(engine, docs, directory):
    engine.ingest_rows(engine.prepare_rows(docs, directory), directory)
    if engine.count() != len(docs):
        raise ValueError("wrong load count")


def phrase_binds(queries):
    return [binding for _, binding, _ in queries.values()]


def embedded_opener(root, backend, docs, queries, terms, forms, cell):
    engine_class = reads.ENGINES[backend]
    packages = native.client_package(backend)

    @contextmanager
    def opened(*, create):
        owner = engine_class(durability="bounded", mem_gb=cell.memory_mib / 1024)
        try:
            if create:
                owner.fresh = True
                owner.open(None, str(root), True)
                arcade_pilot.restore_hup(owner)
                load(owner, docs, str(root))
                owner.close()
                owner.db = None
            owner.db = owner.cx = owner._lib().open_database(str(root / "db"), **owner._kw())
            arcade_pilot.restore_hup(owner)
            settings = dict(arcade_pilot.arcade_settings(owner), packages=packages)
            # The lane probes the phrase form once, before its first timer.
            owner.before_timed(phrase_binds(queries))

            @contextmanager
            def connect():
                yield Arcade(owner.client_thread_copy(), queries, terms, forms), id(owner.db)

            if create:
                cell.check(None)
            yield connect, settings
        finally:
            owner.close()

    return opened


def server_opener(root, backend, docs, queries, terms, forms, cell):
    import arcadedb_server

    engine_class = reads.ENGINES[backend]
    packages = native.client_package(backend)

    def engine():
        return engine_class(durability="bounded", mem_gb=cell.memory_mib / 1024)

    def bind(client):
        client.url_, client.cx, client.sid = native.ARCADE_URL, client, None
        client.sess = native.ArcadeClient()
        client.sess.auth = (arcadedb_server.USER, arcadedb_server.PASSWORD)

    @contextmanager
    def opened(*, create):
        owner = engine()
        if owner.IMAGE != arcadedb_build.image(owner.ARCADEDB_BUILD):
            raise ValueError("unexpected ArcadeDB image")
        db_dir = root / "databases" / owner.DB
        if create == db_dir.is_dir():
            raise ValueError(f"unexpected ArcadeDB store at {db_dir}")
        cmd, env = arcade_pilot.server_command(owner, root)
        owner.opts = owner.java_opts()
        with arcade_pilot.arcade_process(cell, root, cmd, env) as child:
            bind(owner)
            with closing(owner.sess):
                deadline = time.monotonic() + 60
                while child.poll() is None and time.monotonic() < deadline:
                    try:
                        if 200 <= owner.sess.get(native.ARCADE_URL + "/api/v1/ready", timeout=1).status_code < 300:
                            break
                    except OSError:
                        pass
                    time.sleep(0.2)
                else:
                    raise RuntimeError(f"ArcadeDB did not become ready, exit status {child.poll()}")
                cell.check(child.pid)
                if create:
                    owner.server_command(f"create database {owner.DB}")
                    owner._cmd("CREATE DOCUMENT TYPE docs")
                    for name, kind in (
                        ("id", "STRING"),
                        ("share", "INTEGER"),
                        *[(c, "STRING") for c in owner._props()],
                    ):
                        owner._cmd(f"CREATE PROPERTY docs.{name} {kind}")
                    load(owner, docs, "")
                argv = Path(f"/proc/{child.pid}/cmdline").read_bytes().decode(errors="replace").split("\0")
                settings = dict(arcade_pilot.verify_arcade_server(owner, db_dir, argv), packages=packages)
                if f"arcadedb server {arcadedb_build.RELEASE}" not in settings["version"]:
                    raise ValueError(f"unexpected ArcadeDB release: {settings['version']}")
                phrase = owner._probe_phrase() if any(b.get("op") == "phrase" for b in phrase_binds(queries)) else None
                if phrase:
                    owner._cmd("DROP TYPE phraseprobe UNSAFE")

            @contextmanager
            def connect():
                client = engine()
                bind(client)
                client._phrase = phrase
                with closing(client.sess):
                    yield Arcade(client, queries, terms, forms), id(client.sess)

            yield connect, settings

    return opened


def elastic_command(root, heap):
    options = {
        "path.data": root / "data",
        "path.logs": root / "logs",
        "discovery.type": "single-node",
        "xpack.security.enabled": "false",
        "ingest.geoip.downloader.enabled": "false",
        "http.host": "127.0.0.1",
        "transport.host": "127.0.0.1",
        **time_limits.ELASTIC_SERVER_ENV,
    }
    cmd = [str(ES_HOME / "bin" / "elasticsearch"), *(f"-E{key}={value}" for key, value in options.items())]
    return cmd, {"ES_PATH_CONF": str(root / "config"), "ES_JAVA_OPTS": f"-Xmx{heap}", "ES_TMPDIR": "/tmp"}


def elastic_opener(root, docs, queries, terms, forms, cell):
    if version("elasticsearch") != ES_SDK:
        raise ValueError(f"unexpected elasticsearch package: {version('elasticsearch')}")
    engine_class = reads.ENGINES[ES]

    heap_settings = {}

    def engine():
        client = engine_class(durability="bounded", mem_gb=cell.memory_mib / 1024)
        client.port, client.jvm_settings = 9200, heap_settings
        return client

    def settings_of(client):
        seen = client.settings()
        wrong = {k: seen.get(k) for k, v in client.expected_settings().items() if seen.get(k) != v}
        if wrong:
            raise ValueError(f"unexpected Elasticsearch settings: {wrong}")
        return seen

    @contextmanager
    def opened(*, create):
        heap = vendor_memory.jvm_heap(cell.memory_mib / 1024)
        if create:
            # The server writes its keystore into its configuration directory.
            shutil.copytree(ES_HOME / "config", root / "config", copy_function=shutil.copyfile)
        cmd, env = elastic_command(root, heap)
        errors = []
        try:
            with open(root / "server.log", "a+b") as log:
                with cell.process(
                    root, cmd, errors, log=log, extra_env=env, stop_codes=(0, 143, -15), stop_s=120
                ) as child:
                    owner = engine()
                    owner.client_connect(False)
                    with closing(owner.es):
                        deadline = time.monotonic() + 180
                        while True:
                            try:
                                owner.es.cluster.health(wait_for_status="yellow", timeout="1s")
                                break
                            except Exception as exc:
                                if child.poll() is not None or time.monotonic() > deadline:
                                    tail = os.pread(
                                        log.fileno(), 3000, max(0, os.fstat(log.fileno()).st_size - 3000)
                                    ).decode(errors="replace")
                                    raise RuntimeError(f"Elasticsearch did not start: {exc}: {tail}") from exc
                                time.sleep(0.5)
                        cell.check(child.pid)
                        # The lane's heap check. There is no Docker in the container, so it reads no server log.
                        heap_settings.update(vendor_memory.elasticsearch_heap(owner.es, "", heap))
                        if create:
                            body, mappings = owner._index_body(refresh=False)
                            owner.es.indices.create(index="docs", settings=body, mappings=mappings)
                            load(owner, docs, "")
                            owner.es.indices.put_settings(index="docs", settings={"refresh_interval": "1s"})
                        health = owner.es.cluster.health(index="docs", wait_for_status="green", timeout="60s")
                        if health["timed_out"]:
                            raise RuntimeError(f"Elasticsearch index is {health['status']}")
                        info = owner.es.info()["version"]["number"]
                        if info != ES_VERSION:
                            raise ValueError(f"unexpected Elasticsearch version: {info}")
                        settings = dict(settings_of(owner), version=info, packages={"elasticsearch": ES_SDK})

                    @contextmanager
                    def connect():
                        client = engine()
                        client.client_connect(False)
                        with closing(client.es):
                            settings_of(client)
                            yield Elastic(client, queries, terms, forms), id(client.es)

                    yield connect, settings
        except BaseException as exc:
            for error in errors:
                exc.add_note(error)
            raise
        if errors:
            raise RuntimeError("; ".join(errors))

    return opened


def opener(root, backend, docs, queries, terms, forms, cell):
    if backend == ES:
        return elastic_opener(root, docs, queries, terms, forms, cell)
    if backend in EMBEDDED:
        return embedded_opener(root, backend, docs, queries, terms, forms, cell)
    return server_opener(root, backend, docs, queries, terms, forms, cell)
