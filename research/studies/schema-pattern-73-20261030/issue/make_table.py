"""Generate the markdown table of draft.md from ../run.out (never typed by hand).
Usage: uv run --no-project python make_table.py [../run.out]
Reads `== <QUANT> <schema> <mode>` sections and their `RESULT after ... page_cache_MiB X` line."""
import re
import sys
from pathlib import Path

path = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "run.out")
cache: dict[tuple[str, str, str], float] = {}
cur = None
for line in path.read_text().splitlines():
    m = re.match(r"^== (\S+) (\S+) (\S+)$", line)
    if m:
        cur = m.groups()
        continue
    m = re.match(r"^RESULT after \S+ \S+ page_cache_MiB ([0-9.]+)", line)
    if m and cur:
        cache[cur] = float(m.group(1))

# (schema, mode, label)
rows = [
    ("inline", "api-search", "Java API `findNeighborsFromVector` (RIDs and distances)"),
    ("inline", "api-fetch", "Java API, then `lookupByRID` of each result"),
    ("inline", "sql-rid", "SQL `SELECT @rid FROM (SELECT expand(vectorNeighbors(...)))`"),
    ("inline", "sql-id", "SQL `SELECT id FROM (...)`"),
    ("inline", "sql-fields", "SQL `SELECT id, title, score FROM (...)`"),
    ("split", "api-search", "split schema, Java API search"),
    ("split", "sql-rid", "split schema, SQL `SELECT @rid FROM (...)`"),
]
out = ["| schema | query | page cache after the queries, INT8 (MiB) | quantization NONE (MiB) |", "|---|---|---|---|"]
for schema, mode, label in rows:
    i8, no = cache.get(("INT8", schema, mode)), cache.get(("NONE", schema, mode))
    if i8 is None or no is None:
        sys.exit(f"missing {schema} {mode}: INT8 {i8} NONE {no}")
    out.append(f"| {schema} | {label} | {i8:.1f} | {no:.1f} |")
ratio = cache[("INT8", "inline", "sql-rid")] / cache[("INT8", "inline", "api-search")]
print("\n".join(out))
print()
print(f"INT8 inline, SQL `@rid` only over Java API search: {ratio:.1f}x")

# Optional: fill draft.md from draft.md.in, so every figure in the prose also comes from run.out.
tpl = Path(__file__).resolve().parent / "draft.md.in"
if tpl.exists():
    vals = {
        "TABLE": "\n".join(out),
        "I8_API": f"{cache[('INT8', 'inline', 'api-search')]:.1f}",
        "I8_SQL": f"{cache[('INT8', 'inline', 'sql-rid')]:.1f}",
        "I8_FETCH": f"{cache[('INT8', 'inline', 'api-fetch')]:.1f}",
        "NONE_API": f"{cache[('NONE', 'inline', 'api-search')]:.1f}",
        "RATIO": f"{ratio:.1f}",
    }
    text = tpl.read_text()
    for k, v in vals.items():
        text = text.replace("{{" + k + "}}", v)
    assert "{{" not in text, "unfilled placeholder"
    (Path(__file__).resolve().parent / "draft.md").write_text(text)
    print("wrote draft.md")
