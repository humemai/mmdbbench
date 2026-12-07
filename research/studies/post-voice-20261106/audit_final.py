"""audit_final.py: the audit of audit.py after the marker was removed again (the owner wanted silent edits): every live body must equal the intended text WITHOUT the marker line, and no body may contain the marker text. Original docstring of audit.py follows.
audit.py: independent post-check of the first-person rewrite. Reads PLAN.applied.json (the originals and the intended texts) and DONE.jsonl, then for every post logged "edited" fetches the LIVE text from GitHub and checks:
  1. the marker line appears exactly once at the very end of a changed body (and nowhere in unchanged ones),
  2. the live text minus the marker differs from the saved ORIGINAL only in pronoun words and their verb forms (transform.verify, a token-level diff: a cut, a truncation, a changed number or name fails),
  3. the live text equals the intended text exactly,
  4. length sanity: the live body is not shorter than the original minus the pronoun shrinkage allowance (a truncation guard that does not depend on the diff),
  5. titles: same rule as bodies without a marker.
Also lists posts logged "changed-upstream-skipped" (edited by someone since the inventory) and anything planned but not logged. Read-only. Prints a summary and every failure."""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from transform import verify  # noqa: E402

D = os.path.expanduser("~/build-scratch/post-voice")
MARK = "\n\n_Edited 2026-11-06: first-person wording only, no other change._"
READ = "query($id:ID!){node(id:$id){__typename ... on Issue{title body} ... on PullRequest{title body} ... on IssueComment{body} ... on Discussion{title body} ... on DiscussionComment{body}}}"
plan = {p["id"]: p for p in json.load(open(f"{D}/PLAN.applied.json"))}
log = {}
for line in open(f"{D}/DONE.jsonl"):
    d = json.loads(line)
    log[d["id"]] = d["status"]


def fetch(i):
    err = ""
    for attempt in range(5):
        r = subprocess.run(["gh", "api", "graphql", "-f", f"query={READ}", "-F", f"id={i}"], capture_output=True, text=True)
        if r.returncode == 0:
            return json.loads(r.stdout)["data"]["node"]
        err = r.stderr[:200]
        time.sleep(10 * (attempt + 1))  # a network timeout or a server error: back off and retry; the audit only reads
    raise RuntimeError(err)


fails, checked = [], 0
for i, p in plan.items():
    if log.get(i) != "edited":
        continue
    live = fetch(i)
    body, title = live.get("body") or "", live.get("title")
    want = p["new_body"][: -len(MARK)] if p["new_body"].endswith(MARK) else p["new_body"]
    if "Edited 2026-11-06" in body:
        fails.append((p["url"], "marker text still present"))
        continue
    if body != want:
        fails.append((p["url"], "live body differs from the intended text without the marker"))
    ok, why = verify(p["old_body"], body)
    if not ok:
        fails.append((p["url"], "body diff: " + why))
    if len(body) < len(p["old_body"]) - 8 * (p["old_body"].lower().count(" we") + p["old_body"].lower().count("our") + p["old_body"].lower().count("we")):
        fails.append((p["url"], f"body shorter than allowed ({len(body)} < {len(p['old_body'])})"))
    if title is not None:
        okt, wt = verify(p["old_title"] or "", title or "")
        if not okt or (title or "") != (p["new_title"] or ""):
            fails.append((p["url"], "title: " + wt))
    checked += 1
skipped = [i for i, s in log.items() if s != "edited"]
missing = [i for i in plan if i not in log]
print(f"audited {checked} live posts; failures {len(fails)}; skipped/changed upstream {len(skipped)}; planned but not logged {len(missing)}")
for u, w in fails[:30]:
    print("  FAIL", u, w)
for i in skipped[:10]:
    print("  SKIPPED", plan[i]["url"] if i in plan else i, log[i])
sys.exit(1 if fails else 0)
