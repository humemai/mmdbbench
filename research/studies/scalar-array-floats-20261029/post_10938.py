"""post_10938.py: the #10938 verification comment from out/scalar10938-{parent,merge}-<sha>.txt (nothing typed)."""
import re
from pathlib import Path
O = Path(__file__).resolve().parent / "out"
runs = [("parent", "2ccdf0c7c1"), ("merge", "313f23e234")]
def parse(role, sha):
    t = (O / f"scalar10938-{role}-{sha}.txt").read_text()
    out = {}
    for blk in t.split("--- JDK ")[1:]:
        jdk = blk.split()[0]
        bl = next(l for l in blk.splitlines() if "case=B-load-then-index" in l)
        dl = next(l for l in blk.splitlines() if "kind=DOCUMENT" in l)
        def between(line, a, z): i = line.index(a) + len(a); return line[i:line.index(z, i)] if z in line[i:] else line[i:]
        b = dict(rows=between(bl, "rows=", " "), stored=between(bl, "stored=[", "] scalarInsert="), scalar=between(bl, "scalarInsert=", " ").rstrip(":"),
                 nb=(bl.split("neighborsFound ", 1)[1].strip() if "neighborsFound " in bl else "-"))
        dscalar = between(dl, "scalarInsert=", ":")
        dmsg = dl.split("scalarInsert=", 1)[1].split(": ", 1)[1].split(" found in")[0].split(" as key")[0] if ": " in dl.split("scalarInsert=", 1)[1] else ""
        build = re.search(r"\(build ([0-9a-f]{40})", blk)[1]
        assert build.startswith(sha), (role, jdk, build)
        out[jdk] = dict(b_rows=b['rows'], b_stored=b['stored'], b_scalar=b['scalar'], b_nb=b['nb'], d_scalar=dscalar, d_msg=dmsg, build=build[:10])
    return out
res = {r: parse(r, s) for r, s in runs}
rows = []
for r, s in runs:
    for jdk, v in res[r].items():
        rows.append(f"| `{s}` ({r}) | {jdk} | `{v['d_scalar']}`: {v['d_msg']} | rows {v['b_rows']}, stored `[{v['b_stored']}]`, scalar insert: `{v['b_scalar']}` | {v['b_nb']} |")
print(f"""Verified on the merge of #10964 (`313f23e234`) against its parent (`2ccdf0c7c1`), embedded, JDK 21 and 25, with the repro from the issue (each run prints the engine build, checked against the commit):

| commit | JDK | index first: scalar insert | rows first, then `CREATE INDEX ... LSM_VECTOR` | neighbours found |
|---|---:|---|---|---|
{chr(10).join(rows)}

On the parent a scalar written before the index exists is stored as a `Double`, the index builds over it and that row is never found; on the merge every write of a scalar to the `ARRAY_OF_FLOATS` property is refused at the write, with or without an index, so nothing is left for the build to skip. Thanks for the fix.""")
