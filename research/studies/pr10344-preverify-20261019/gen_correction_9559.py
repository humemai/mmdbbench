# REMOVE WHEN: the correction on Discussion #9559 is posted. Writes correction-9559.md from out/timing.txt and out/http.txt.
import re, statistics as st
from pathlib import Path
P = Path(__file__).resolve().parent
t = {}
for l in (P / "out/timing.txt").read_text().splitlines():
    m = re.match(r"(main|head) (\d+) LOAD \d+ in [\d.]+ s BUILD_MS (\d+) entries (\d+)", l)
    if m: t.setdefault((m.group(1), int(m.group(2))), []).append(int(m.group(3)) / 1000)
med = {k: st.median(v) for k, v in t.items()}
h = (P / "out/http.txt").read_text()
main_sorted = re.search(r"main HTTPRESULT mode SORTED status (\d+) index exists (\w+)", h).groups()
head_sorted = re.search(r"head HTTPRESULT mode SORTED status (\d+) index exists (\w+)", h).groups()
detail = re.search(r'main HTTPRESULT mode SORTED .*?"detail":"([^"]+)"', h).group(1)
assert main_sorted == ("500", "false") and head_sorted == ("200", "true")
body = f"""@warframesam **A correction to my workaround above: `buildMode: 'SORTED'` does not work from Studio or the HTTP API on current main (the 26.11.1 snapshot you run).** I measured it embedded, where no transaction is open. Every HTTP command, Studio's included, runs inside an auto-commit transaction, and the sorted build refuses any active transaction: through `POST /api/v1/command` it answers HTTP {main_sorted[0]} (`{detail}`) and creates no index. Sorry for the wrong pointer.

lvca's #10344 fixes both. A UNIQUE index on a type that already holds 10,000 records or more now takes the sorted build by default, and `SORTED` runs inside the empty auto-commit transaction (HTTP {head_sorted[0]} on its head). On the head, the default build of 1M records took {med[('head', 1000000)]:.1f} s instead of {med[('main', 1000000)]:.1f} s, 2M {med[('head', 2000000)]:.1f} s instead of {med[('main', 2000000)]:.1f} s, and a duplicate id is still refused. Until it ships in 26.11.1, the default build from Studio is the one that works, at the old speed.
"""
(P / "correction-9559.md").write_text(body); print(body)
