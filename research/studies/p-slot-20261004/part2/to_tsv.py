"""SF1 line items and parts as TSV for the Java repro, prepared exactly as l1_tpc.py prepares them
(l_shipdate as str, the three DECIMAL columns as float64, written with repr so Java parses the same
doubles json.dumps sends), streamed in the lane's 122,880-row batches.
Usage: uv run --with pyarrow --with pandas python to_tsv.py <tpch dir> <out dir>
"""
import os
import sys

import pyarrow.parquet as pq

src, out = sys.argv[1], sys.argv[2]
LI_COLS = ["l_orderkey", "l_partkey", "l_quantity", "l_extendedprice", "l_discount", "l_returnflag",
           "l_linestatus", "l_shipdate", "l_shipmode"]
n = 0
with open(os.path.join(out, "sf1_lineitem.tsv"), "w") as f:
    for b in pq.ParquetFile(os.path.join(src, "sf1_lineitem.parquet")).iter_batches(batch_size=122_880, columns=LI_COLS):
        df = b.to_pandas()
        df["l_shipdate"] = df["l_shipdate"].astype(str)
        for c in ("l_quantity", "l_extendedprice", "l_discount"):
            df[c] = df[c].astype("float64")
        for t in df.itertuples(index=False):
            f.write(f"{int(t.l_orderkey)}\t{int(t.l_partkey)}\t{float(t.l_quantity)!r}\t{float(t.l_extendedprice)!r}\t"
                    f"{float(t.l_discount)!r}\t{t.l_returnflag}\t{t.l_linestatus}\t{t.l_shipdate}\t{t.l_shipmode}\n")
            n += 1
part = pq.read_table(os.path.join(src, "sf1_part.parquet"), columns=["p_partkey", "p_retailprice"]).to_pandas()
with open(os.path.join(out, "sf1_part.tsv"), "w") as f:
    for t in part.itertuples(index=False):
        f.write(f"{int(t.p_partkey)}\t{float(t.p_retailprice)!r}\n")
print(f"lineitem {n} part {len(part)}")
