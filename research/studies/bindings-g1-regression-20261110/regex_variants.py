"""REMOVE WHEN: the g1 regression (README.md here) is fixed. Pure Python, no JVM: the cost of ways to decide 'may the JSON text of one g1 chunk hold an integer token beyond 64 bits', on the same 5,000 rows as g1_regression.py."""
import itertools, json, re, statistics, sys, time
PC = time.perf_counter
rows_n = 5000
r = list(range(rows_n))
chunk = [{"id": i, "name": f"person_{i}", "age": 18 + (i * 37) % 73, "city": f"city_{(i * 11) % 50}"} for i in r]
floaty = [{"id": i, "w": (i + 1) / 3e3, "x": ((i * 7919) % 1000003) / 7.0} for i in r]
snow = [{"id": 1_700_000_000_000_000_000 + i, "name": f"p{i}"} for i in r]
sys.path.insert(0, sys.argv[1])
def med(fn, reps=200):
    ts = []
    for _ in range(reps):
        t0 = PC(); fn(); ts.append(PC() - t0)
    return 1000 * statistics.median(ts)
limit = str(2**63)
parts = [r"[0-9]{20,}"]
for i, digit in enumerate(limit):
    low = int(digit) if i == len(limit) - 1 else int(digit) + 1
    if low <= 9:
        parts.append(f"{limit[:i]}[{low}-9][0-9]{{{len(limit) - 1 - i}}}")
cur = re.compile(r"(?<![.0-9])(?:" + "|".join(parts) + ")")
V = {"current": cur, "V1 [0-9]{19}": re.compile(r"[0-9]{19}"), "V2 [^.0-9][0-9]{19}": re.compile(r"[^.0-9][0-9]{19}"),
     "V3 (?<![.0-9])[0-9]{19}": re.compile(r"(?<![.0-9])[0-9]{19}"), "V4 \\d{19}": re.compile(r"\d{19}")}
for label, data in (("g1", chunk), ("floaty", floaty), ("snowflake", snow)):
    text = json.dumps(data)
    print(f"== {label}: {len(text)} bytes")
    for name, pat in V.items():
        print(f"  {name:28s} {med(lambda: pat.search(text)):8.4f} ms  hit={bool(pat.search(text))}")
    # the column way: min/max of each int column, join + isascii of each str column
    def cols():
        for key in data[0]:
            col = [row[key] for row in data]
            kinds = set(map(type, col))
            if kinds == {int}:
                if not (-2**63 <= min(col) and max(col) <= 2**63 - 1):
                    return True
            elif kinds == {str}:
                if not "".join(col).isascii():
                    return True
        return False
    print(f"  {'columns (list+min+max/join)':28s} {med(cols):8.4f} ms")
    def cols2():
        for key in data[0]:
            col = list(map(dict.get, data, itertools.repeat(key)))
            kinds = set(map(type, col))
            if kinds == {int}:
                if not (-2**63 <= min(col) and max(col) <= 2**63 - 1):
                    return True
        return False
    print(f"  {'int columns only (map dict.get)':28s} {med(cols2):8.4f} ms")
