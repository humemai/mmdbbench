"""Private served ArcadeDB KV pilot with independent clients and no retries."""

from contextlib import closing, contextmanager
from importlib.metadata import version
from pathlib import Path
import re
import time

import arcade_pilot
import arcadedb_build
import lean_http
import multi_client as driver


class Client(lean_http.LeanSession):
    def request(self, method, url, *, timeout=None, **kwargs):
        limit = driver.DEADLINE if timeout is None else min(timeout, driver.DEADLINE)
        return super().request(method, url, timeout=limit, **kwargs)


def load(owner, database, data, initial):
    session = owner.cx
    response = session.http.post(owner.url_ + "/api/v1/server", json={"command": "create database " + database})
    if response.status_code >= 300:
        raise RuntimeError(f"HTTP {response.status_code}: {response.text}")
    session.run(f"CREATE DOCUMENT TYPE {data.TABLE}")
    for field in (data.KEY_COLUMN, *data.FIELDS):
        session.run(f"CREATE PROPERTY {data.TABLE}.{field} STRING")
    rows = [{data.KEY_COLUMN: key, **values} for key, values in initial.items()]
    for start in range(0, len(rows), owner.LOAD_BATCH):
        session.run(
            f"BEGIN; INSERT INTO {data.TABLE} CONTENT :rows; COMMIT;",
            {"rows": rows[start : start + owner.LOAD_BATCH]},
            language="sqlscript",
        )
    session.run(f"CREATE INDEX ON {data.TABLE} ({data.KEY_COLUMN}) UNIQUE")
    if driver.snapshot(session) != initial:
        raise ValueError("ArcadeDB initial snapshot mismatch")


@contextmanager
def server(root, backend, initial, cell, *, create):
    data, engines = driver.kv_modules()
    owner = engines.ENGINES[backend](durability="bounded", mem_gb=2)
    if owner.IMAGE != arcadedb_build.image(owner.ARCADEDB_BUILD) or version("requests") != "2.34.2":
        raise ValueError("unexpected ArcadeDB image or requests version")
    owner.url_ = "http://127.0.0.1:2480"
    db_dir = root / "databases" / engines.ARCADE_DB
    if db_dir.is_symlink() or db_dir.parent.is_symlink():
        raise ValueError(f"unexpected ArcadeDB store at {db_dir}")
    if create and db_dir.exists():
        raise ValueError(f"ArcadeDB store already exists: {db_dir}")
    if not create and not db_dir.is_dir():
        raise ValueError(f"missing ArcadeDB store: {db_dir}")
    cmd, env = arcade_pilot.server_command(owner, root)

    def session():
        return engines.ArcadeServerSession(
            owner.url_,
            engines.ARCADE_DB,
            (owner.USER, owner.PASSWORD),
            retry=False,
            http=Client(retry_reused=False),
        )

    @contextmanager
    def connect():
        with closing(session()) as worker:
            yield worker, id(worker.http)

    with arcade_pilot.arcade_process(cell, root, cmd, env) as child:
        with closing(session()) as owner.cx:
            deadline = time.monotonic() + 60
            while child.poll() is None and time.monotonic() < deadline:
                try:
                    response = owner.cx.http.get(owner.url_ + "/api/v1/ready", timeout=1)
                    if 200 <= response.status_code < 300:
                        break
                except OSError:
                    pass
                time.sleep(0.2)
            else:
                raise RuntimeError(f"ArcadeDB did not become ready, exit status {child.poll()}")
            cell.check(child.pid)
            if create:
                load(owner, engines.ARCADE_DB, data, initial)
            argv = Path(f"/proc/{child.pid}/cmdline").read_bytes().decode(errors="replace").split("\0")
            settings = arcade_pilot.verify_arcade_server(owner, db_dir, argv)
            if not re.match(rf"arcadedb server {re.escape(arcadedb_build.RELEASE)}(?:\s|$)", settings["version"]):
                raise ValueError(f"unexpected ArcadeDB release: {settings['version']}")
        yield connect, settings
