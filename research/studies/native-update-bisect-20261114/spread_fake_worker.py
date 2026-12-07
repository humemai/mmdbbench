#!/usr/bin/env python3
"""REMOVE WHEN: the native-update-bisect study (README.md here) is finished.
spread_fake_worker.py UNIT (README amendment 6): the FAKE worker of the dry run dry_spread.sh. It replaces bisect_ab.py only when NUB_SPREAD_FAKE names a fake sandbox (env-spread.sh then points PROG here); it imports nothing, times nothing real and starts no engine.
It prints the same line shapes as bisect_ab.py for the unit n_crudcell (INFO arm, INFO engine_settings, RESULT, PARITY, INFO digest, CHECK ok), with synthetic per-operation values: a base value per figure times a per-arm factor (NUB_FAKE_MULT, "P=1.32,B=0.98,..."; default 1.0) times a small
random factor (+/- 0.5 percent). The version it prints is read from arcadedb/VERSION of the tree it was given (NUB_TREE), so the dry run can check which fake tree each arm really used (Z must use the tree of A)."""
import os
import random
import sys


def main():
    unit = sys.argv[1] if len(sys.argv) > 1 else "?"
    arm = os.environ.get("NUB_ARM", "?")
    tree = os.environ.get("NUB_TREE", "")
    ver_file = os.path.join(tree, "arcadedb", "VERSION")
    ok = os.path.isfile(ver_file)
    version = open(ver_file).read().strip() if ok else "missing"
    mult = {k: float(v) for k, v in (kv.split("=") for kv in os.environ.get("NUB_FAKE_MULT", "").split(",") if "=" in kv)}
    rnd = random.Random()
    f = mult.get(arm, 1.0)
    out = [f"INFO arm unit={unit} arm={arm} backend=native version={version} commit=fake tree_ok={ok} cpus=2", "INFO engine_settings fake txWalFlush=0"]
    base = {"n_cmd_insert_cell": 89.0, "n_cmd_read_cell": 50.0, "n_cmd_update_cell": 84.0 * f, "n_cmd_delete_cell": 180.0, "n_cmd_neworder_cell": 300.0, "n_cmd_payment_cell": 250.0, "n_cell_build_s": 9.0}
    for name, v in base.items():
        out.append(f"RESULT {name} {v * (1 + rnd.uniform(-0.005, 0.005)):.6f} " + ("s" if name.endswith("_s") else "us"))
    for name in ("n_cmd_insert_cell", "n_cmd_read_cell", "n_cmd_update_cell", "n_cmd_delete_cell", "n_cell_load", "warmup_state", "n_cell_orders_new", "n_cell_stock", "n_cell_orders_paid", "n_cell_payments"):
        out += [f"PARITY {name} ok abcd1234ef -", f"INFO digest {name} abcd1234ef"]
    out += ["INFO cell_load fake writers=1 buckets=1", f"CHECK ok {unit}" if ok else "ERR n_cell_load fake worker: no arcadedb/VERSION in the tree"]
    print("\n".join(out))


if __name__ == "__main__":
    main()
