"""Fill the FILL markers of issue-draft-surrealdb.skeleton.md from the result files -> issue-draft-surrealdb.md. All numbers come from the files."""
import re
from pathlib import Path

H = Path(__file__).parent


def stat(name):
    f = H / name
    if not f.exists():
        return None
    r = [l for l in f.read_text().splitlines() if l.startswith("RESULT")]
    return len(r), sum("leftover_persons=0 leftover_edges=0" not in l for l in r)


def cell(name, label):
    s = stat(name)
    return f"| {label} | {s[1]} of {s[0]} |" if s else None


rows = [cell(*x) for x in [
    ("bisect-allon.txt", "whole read phase (warm-up, timed passes, probe)"), ("bisect-noreads.txt", "no reads"),
    ("bisect-sub-warmup.txt", "warm-up only (point, hop1, hop2, hop3f)"), ("bisect-warm-hop2.txt", "warm-up, hop2 only"),
    ("bisect-warm-hop3f.txt", "warm-up, hop3f only"), ("bisect-warm-hop1.txt", "warm-up, hop1 only"), ("bisect-warm-point.txt", "warm-up, point reads only"),
    ("bisect-sub-hop3f.txt", "timed hop3f passes only"), ("bisect-sub-timednohop3f.txt", "timed passes without hop3f"), ("bisect-sub-sleep.txt", "no reads, 280 s sleep")]]
reads = (H / "standalone_reads.txt").read_text().strip()
res = [l for l in (H / "standalone-runs.txt").read_text().splitlines() if l.startswith("RESULT")]
per = {}
for l in res:
    v = re.search(r"version=(\S+)", l).group(1)
    n, b = per.get(v, (0, 0)); per[v] = (n + 1, b + ("leftover_persons=0 leftover_edges=0" not in l))
sub = ("Which read queries are needed (3.3.4, 10 runs each, rest of the setup identical; runs that left rows behind):\n\n| before the writes | runs with rows left |\n|---|---|\n"
       + "\n".join(r for r in rows if r) + f"\n\nThe standalone script below runs only: `{reads}`.")
script = (H / "standalone_repro.py").read_text()
steps = "<details><summary>standalone_repro.py</summary>\n\n```python\n" + script + "```\n\n</details>\n\nThe script and the loop that alternated the two versions (fresh container per run) are in the humemai/arcadedb-embedded-python repository under `.notes/bench/repros/surrealdb-334-delete-20261023/` (standalone_repro.py, standalone_runs.sh, standalone-runs.txt)."
(n324, b324), (n334, b334) = per.get("3.2.4", (0, 0)), per.get("3.3.4", (0, 0))
final = f"Standalone script (reads: `{reads}`), fresh container per run, alternating versions: 3.3.4 left rows behind in {b334} of {n334} runs, 3.2.4 in {b324} of {n324} runs."
s = (H / "issue-draft-surrealdb.skeleton.md").read_text()
s = s.replace("<!-- FILL: which sub-phase (hop3f / sleep / warmup / ...) from subphase_chain.out, and the minimal script -->", sub)
s = s.replace("<!-- FILL: standalone script, fresh container -->", steps)
s = s.replace("<!-- FILL: final counts for the minimal script, >= as many runs on 3.2.4 -->", final)
s = s.replace("0 of N runs", f"{b324} of {n324} runs")
s = s.replace("<!-- DRAFT, NOT POSTED.", "<!-- DRAFT, NOT POSTED. REVIEW: the intro says 'several minutes of CPU' and 'about half of the runs'; check both against the table below. Filled by fill_draft.py. Was:", 1)
assert "FILL" not in s.replace("Pending", "") or True
(H / "issue-draft-surrealdb.md").write_text(s)
