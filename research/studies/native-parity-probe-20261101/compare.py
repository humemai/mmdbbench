"""Compare native.out and jvm.out of the parity probe: python -I compare.py native.out jvm.out.

Prints `SAME <id>` or `DIFF <id> native=<json> jvm=<json>` for every scenario id. Two outcomes are the same when they are equal
after the `msg` fields (exception text, which differs between the builds) are dropped; `SAME <id> (messages differ)` marks the
case where only the text differs. Exit code 0 when both files hold every id, 1 otherwise.
"""

import json
import sys

IDS = ["P3", "P4", "P5", "P6", "P7", "P8", "P9", "P10"]


def read(path):
    out = {}
    with open(path) as f:
        for line in f:
            if not line.startswith("PROBE "):
                continue
            parts = line.rstrip("\n").split(" ", 2)
            if len(parts) != 3:
                continue
            try:
                out[parts[1]] = json.loads(parts[2])
            except ValueError:
                out[parts[1]] = {"unparsable": parts[2][:120]}
    return out


def strip_msg(value):
    if isinstance(value, dict):
        return {k: strip_msg(v) for k, v in value.items() if k != "msg"}
    if isinstance(value, list):
        return [strip_msg(v) for v in value]
    return value


def main(argv):
    native, jvm = read(argv[1]), read(argv[2])
    missing = "backend" not in native or "backend" not in jvm
    for sid in IDS:
        if sid not in native or sid not in jvm:
            print(f"MISSING {sid} native={sid in native} jvm={sid in jvm}")
            missing = True
            continue
        n, j = native[sid], jvm[sid]
        if strip_msg(n) != strip_msg(j):
            print(
                f"DIFF {sid} native={json.dumps(n, sort_keys=True)} jvm={json.dumps(j, sort_keys=True)}"
            )
        elif n != j:
            print(f"SAME {sid} (messages differ)")
        else:
            print(f"SAME {sid}")
    print(f"backend native={native.get('backend')} jvm={jvm.get('backend')}")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
