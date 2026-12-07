"""Compare native.out and jvm.out of probe.py cell by cell.

Usage: python -I compare.py native.out jvm.out compare.out

Prints into compare.out: one SAME/DIFF line per cell, a summary, and the sections EXC-MSG-DIFF, BOTH-RAISE and
INPUT-MISMATCH (object readers) / INPUT-MISMATCH-COLUMNAR (informational). A DIFF is a lead to verify, not a verdict.
Exit code 0 always (run.sh decides pass or fail from the PLAN/DONE lines).
"""

import json
import sys
from collections import Counter

# readers that hand back the Python object the record holds; the other readers change the type on purpose
OBJECT_READERS = {
    "to_list",
    "to_list_star",
    "result_get",
    "first_get",
    "to_dict",
    "record_get",
    "lookup_rid",
}


def parse(path):
    cells = {}
    order = []
    plan = done = None
    backend = ""
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.rstrip("\n")
            if line.startswith("PLAN "):
                plan = int(line.split()[1])
            elif line.startswith("DONE "):
                done = int(line.split()[1])
            elif line.startswith("VAL backend "):
                backend = line[len("VAL backend ") :]
            elif line.startswith("VAL "):
                cell, _, text = line[4:].partition(" ")
                if cell not in cells:
                    order.append(cell)
                cells[cell] = text
    return cells, order, plan, done, backend


def load(text):
    try:
        return json.loads(text)
    except ValueError:
        return None


def is_exc(obj):
    return isinstance(obj, dict) and "exc" in obj


def main():
    native_path, jvm_path, out_path = sys.argv[1:4]
    nat, nat_order, nat_plan, nat_done, nat_backend = parse(native_path)
    jvm, jvm_order, jvm_plan, jvm_done, jvm_backend = parse(jvm_path)

    compared = [c for c in nat_order if not c.startswith("info/")]
    extra = [c for c in jvm_order if c not in nat and not c.startswith("info/")]
    compared += extra

    lines = []
    same = diff = msg_only = missing = 0
    diff_by_value, diff_by_write, diff_by_read = Counter(), Counter(), Counter()
    msg_lines, both_raise, mismatch, mismatch_col = [], [], [], []

    for cell in compared:
        a, b = nat.get(cell), jvm.get(cell)
        if a is None or b is None:
            missing += 1
            diff += 1
            lines.append(f"DIFF {cell} native={a if a is not None else '<MISSING>'} jvm={b if b is not None else '<MISSING>'}")
            tally(cell, diff_by_value, diff_by_write, diff_by_read)
            continue
        ja, jb = load(a), load(b)
        if a == b:
            lines.append(f"SAME {cell}")
            same += 1
        elif is_exc(ja) and is_exc(jb) and ja.get("exc") == jb.get("exc"):
            lines.append(f"SAME {cell}")
            same += 1
            msg_only += 1
            msg_lines.append(f"EXC-MSG-DIFF {cell} native={a} jvm={b}")
        else:
            diff += 1
            lines.append(f"DIFF {cell} native={a} jvm={b}")
            tally(cell, diff_by_value, diff_by_write, diff_by_read)
        parts = cell.split("/")
        if len(parts) == 4:
            reader = parts[3]
            if reader == "write" and is_exc(ja) and is_exc(jb):
                both_raise.append(f"BOTH-RAISE {cell} native={ja['exc']} jvm={jb['exc']}")
            if (
                isinstance(ja, dict)
                and isinstance(jb, dict)
                and ja.get("eq") is False
                and jb.get("eq") is False
            ):
                line = f"INPUT-MISMATCH {cell} native={a} jvm={b}"
                (mismatch if reader in OBJECT_READERS else mismatch_col).append(line)

    out = []
    out.append(f"native backend: {nat_backend}")
    out.append(f"jvm backend:    {jvm_backend}")
    out.append(f"PLAN native={nat_plan} jvm={jvm_plan}  DONE native={nat_done} jvm={jvm_done}")
    out.append("")
    out.extend(lines)
    out.append("")
    out.append("## SUMMARY")
    out.append(
        f"SUMMARY cells={len(compared)} same={same} diff={diff} "
        f"(missing in one build={missing}) exc_msg_only={msg_only} "
        f"input_mismatch_object={len(mismatch)} input_mismatch_columnar={len(mismatch_col)} both_raise={len(both_raise)}"
    )
    out.append("DIFF by value: " + fmt(diff_by_value))
    out.append("DIFF by write path: " + fmt(diff_by_write))
    out.append("DIFF by read path: " + fmt(diff_by_read))
    out.append("")
    out.append(f"## EXC-MSG-DIFF ({len(msg_lines)}): same exception class, different text (counted as SAME above)")
    out.extend(msg_lines)
    out.append("")
    out.append(f"## BOTH-RAISE ({len(both_raise)}): the write raised on both builds (a shared refusal)")
    out.extend(both_raise)
    out.append("")
    out.append(
        f"## INPUT-MISMATCH ({len(mismatch)}): both builds returned something other than the input "
        "(eq=false: type or value differs; see eqv for equality by value)"
    )
    out.extend(mismatch)
    out.append("")
    out.append(
        f"## INPUT-MISMATCH-COLUMNAR ({len(mismatch_col)}): same test for to_json_list/to_columns/to_dataframe/to_arrow, "
        "which change the type on purpose (informational)"
    )
    out.extend(mismatch_col)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")
    print(out[[i for i, s in enumerate(out) if s.startswith("SUMMARY")][0]])


def tally(cell, by_value, by_write, by_read):
    parts = cell.split("/")
    if len(parts) == 4:
        by_value[parts[0]] += 1
        by_write[parts[2]] += 1
        by_read[parts[3]] += 1
    else:
        by_value[cell] += 1


def fmt(counter):
    return ", ".join(f"{k}={v}" for k, v in counter.most_common()) or "none"


if __name__ == "__main__":
    main()
