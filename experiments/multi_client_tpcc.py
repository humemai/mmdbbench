"""Untimed TPC-C-derived transactions against fresh stores."""

import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client as driver  # noqa: E402
import pilot_limit  # noqa: E402

ENGINES = driver.small_pass.registry("table")
import table_engines  # noqa: E402
import table_tpcc as tpcc  # noqa: E402

BACKENDS = driver.TPCC_PILOT
# The short mix from test_table_tpcc, or the lane's complete parameter streams.
SHORT = (200, 20)


def engine(backend):
    placement = ",".join(map(str, sorted(os.sched_getaffinity(0))))
    eng = ENGINES[backend](cpus=placement, mem_gb=2, durability="bounded")
    eng.schema = tpcc.SCHEMA
    return eng


def run_mix(eng, warehouses, clients, full, lane_retries):
    transactions, warm = (tpcc.TRANSACTIONS, tpcc.WARM) if full else SHORT
    settings_ok, bad = eng.settings_ok()
    if not settings_ok:
        raise ValueError(f"unexpected settings: {bad}")
    info = {"version": eng.version(), "settings": eng.settings(), "durability": eng.durability_fields()}
    cell = {"workload": tpcc.workload_of(clients), "tpcc_warehouses": warehouses}
    # The clients are threads or processes of this one: the limit of their operations ends all of them.
    os.environ[pilot_limit.ROOT_ENV] = str(os.getpid())
    try:
        return tpcc.run_cell(
            eng, cell, info, transactions=transactions, warm=warm, pilot=True, lane_retries=lane_retries
        )
    finally:
        del os.environ[pilot_limit.ROOT_ENV]


def trial(backend, store, work, warehouses, clients, full, lane_retries):
    eng = engine(backend)
    try:
        eng.open(str(store), str(work), True)
        row = run_mix(eng, warehouses, clients, full, lane_retries)
    finally:
        eng.close()

    pending = row["pending_check"]
    # Read the actual post-transaction store. Reopening the original load would miss every write.
    with pilot_limit.limit(query="store check", clients=clients):
        verdict = tpcc.check_store(engine(backend), dict(pending, run_dir=str(work), run_vol=None))
    return summarize(backend, row, verdict)


def summarize(backend, row, verdict):
    pending = row["pending_check"]
    counts = {
        kind: {k: values[k] for k in ("count", "committed", "rolled_back", "failed", "retries")}
        for kind, values in row["transactions"].items()
    }
    return {
        "backend": backend,
        "version": row["version"],
        "settings": row["settings"],
        "durability": row["durability"],
        "clients": row["clients"],
        "warehouses": row["tpcc_warehouses"],
        "transactions": counts,
        "max_tries": row["max_tries"],
        "conflicts": row["retries"] + row["failed_transactions"],
        "warm_failed": row["warm_failed"],
        "warm_retries": row["warm_retries"],
        "planned_rollbacks": row["planned_rollbacks"],
        "failed_before_rollback": row["failed_before_rollback"],
        "rollbacks_due": pending["rollbacks_due"],
        "rolled_back": pending["rolled_back"],
        "ok": row["stream_verified"] and row["failed_transactions"] == 0 and verdict["answer_ok"],
        **verdict,
        **{
            key: row[key]
            for key in (
                "ops",
                "warm_ops",
                "per_client",
                "client_mode",
                "client_windows_overlap",
                "isolation",
                "stream_verified",
                "tpcc_stream_sha256",
                "tpcc_note",
                "retries",
                "failed_transactions",
            )
        },
    }


def load_counts(files):
    manifest = json.loads((files / "tpcc.json").read_text())
    return {t: manifest["files"][t + ".tbl"]["rows"] for t in tpcc.TABLES}


def pilot(backend, counts, *, warehouses=1, full=False, lane_retries=False):
    if backend not in BACKENDS or warehouses not in (1, 2) or not counts or any(n not in driver.COUNTS for n in counts):
        raise ValueError("invalid pilot configuration")
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        files = Path(tpcc.data_dir(temp, warehouses))
        store = root / "store"
        loader = engine(backend)
        try:
            loaded = loader.load(str(files), str(store))
        finally:
            loader.close()
        if loaded["rows"] != load_counts(files):
            raise ValueError("incorrect load counts")
        for clients in counts:
            with tempfile.TemporaryDirectory(dir=root) as work:
                row = trial(backend, store, work, warehouses, clients, full, lane_retries)
            yield row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=BACKENDS, required=True)
    parser.add_argument("--clients", type=int, choices=driver.COUNTS, nargs="+", default=driver.COUNTS)
    parser.add_argument("--warehouses", type=int, choices=(1, 2), default=1)
    parser.add_argument("--full", action="store_true", help="Use the normal transaction count on this fixture.")
    parser.add_argument(
        "--lane-retries", action="store_true", help="Separate diagnostic with the table lane's conflict retries."
    )
    args = parser.parse_args()
    table_engines.install_term_handlers()
    ok = True
    for row in pilot(
        args.backend, args.clients, warehouses=args.warehouses, full=args.full, lane_retries=args.lane_retries
    ):
        print(json.dumps(row), flush=True)
        ok &= row["ok"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
