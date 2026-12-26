"""Find the published SNB BI parameter sets that return rows, the positions of `graph_snb_bi.PICKS`.

    uv run --no-project --with sqlean.py==3.55.0 --with numpy --with pyarrow --with pytest python pick_snb_bi_parameters.py STORE PARAMETERS [VARIANT ...]

STORE is a folder with the SQLite reference's store of an SF1 data root (`make-snb-bi`, then the load of `graph_snb_bi.ENGINES["sqlite"]`), PARAMETERS the unpacked `parameters-sf1`.
For each variant it runs the published sets in the order of the file until five return rows, or to the end of the file, and prints their positions. It exits 1 when they differ from
the ones the data root uses. Without variants it takes all 28; BI16b and BI20a run all of their sets.
"""

import os
import sys
import tempfile

LANES = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(LANES, "graph_lanes"), LANES, os.path.join(LANES, "table_lanes")]
import graph_cli  # noqa: E402, F401  (puts the lanes on the path)
import graph_snb_bi as bi  # noqa: E402

WANTED = 5


def positions(answer, rows):
    """The positions of the first five of `rows` whose answer is not empty; the first five of all when there are not so many."""
    found = []
    for i, p in enumerate(rows):
        if answer(p):
            found.append(i)
            if len(found) == WANTED:
                return found
    return list(range(min(WANTED, len(rows))))


def main(store, parameters, variants):
    differ, checked = 0, set()
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(store))) as run:
        eng = bi.ENGINES["sqlite"](cpus="0-1", mem_gb=4)
        eng.open(store, os.path.join(run, "run"), False)
        for q, published in bi._read_parameters(parameters).items():
            for variant in sorted({v for v, _ in published}):
                if variants and variant not in variants:
                    continue
                checked.add(variant)
                got = positions(lambda p, q=q: eng.sql(q, p), [p for v, p in published if v == variant])
                used = list(bi.PICKS["1"].get(variant, range(WANTED)))
                differ += got != used
                print(f"BI{variant}: {got}" + ("" if got == used else f"  the data root uses {used}"), flush=True)
        eng.close()
    unknown = sorted(set(variants) - checked)
    if unknown:
        print(f"no such variant: {', '.join(unknown)} (they are named 1, 2a, 2b, 3, ...)", file=sys.stderr)
    return 1 if differ or unknown else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2], sys.argv[3:]))
