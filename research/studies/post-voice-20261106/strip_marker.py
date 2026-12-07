"""strip_marker.py MODE: remove the "_Edited 2026-11-06: ..._" marker line that apply.py appended to every changed body (the owner did not want it on GitHub).
  plan   count the posts whose live body is exactly the intended text with the marker; nothing is written.
  apply  for each such post: re-read, check live == new_body (with marker), write new_body minus marker, re-read and compare exactly; log STRIPPED.jsonl; resumable; stops at the first mismatch.
Titles are never touched. A post whose live body is neither the marked text nor already the stripped text is skipped and listed (edited by someone since)."""
import json
import os
import subprocess
import sys
import time

D = os.path.expanduser("~/build-scratch/post-voice")
MARK = "\n\n_Edited 2026-11-06: first-person wording only, no other change._"
mode = sys.argv[1] if len(sys.argv) > 1 else "plan"
READ = "query($id:ID!){node(id:$id){__typename ... on Issue{body} ... on PullRequest{body} ... on IssueComment{body} ... on Discussion{body} ... on DiscussionComment{body}}}"
MUT = {
    "issue": "mutation($id:ID!,$b:String){updateIssue(input:{id:$id,body:$b}){issue{id}}}",
    "pr": "mutation($id:ID!,$b:String){updatePullRequest(input:{pullRequestId:$id,body:$b}){pullRequest{id}}}",
    "issue_comment": "mutation($id:ID!,$b:String!){updateIssueComment(input:{id:$id,body:$b}){issueComment{id}}}",
    "discussion": "mutation($id:ID!,$b:String){updateDiscussion(input:{discussionId:$id,body:$b}){discussion{id}}}",
    "discussion_comment": "mutation($id:ID!,$b:String!){updateDiscussionComment(input:{commentId:$id,body:$b}){comment{id}}}",
}


def gh_json(payload):
    err = ""
    for attempt in range(5):
        p = "/tmp/claude-1000/post-voice-strip-req.json"
        os.makedirs(os.path.dirname(p), exist_ok=True)
        json.dump(payload, open(p, "w"))
        r = subprocess.run(["gh", "api", "graphql", "--input", p], capture_output=True, text=True)
        if r.returncode == 0:
            d = json.loads(r.stdout)
            if "errors" not in d:
                return d["data"]
            err = json.dumps(d["errors"])[:300]
        else:
            err = r.stderr[:300]
        time.sleep(15 * (attempt + 1))
    raise RuntimeError(err)


plan = [p for p in json.load(open(f"{D}/PLAN.applied.json")) if p["new_body"].endswith(MARK)]
done_ids = set()
if os.path.exists(f"{D}/STRIPPED.jsonl"):
    done_ids = {json.loads(l)["id"] for l in open(f"{D}/STRIPPED.jsonl")}
logged = {json.loads(l)["id"] for l in open(f"{D}/DONE.jsonl") if json.loads(l)["status"] == "edited"}
plan = [p for p in plan if p["id"] in logged]
print(f"posts with a marker in the plan: {len(plan)}; already stripped: {len(done_ids)}")
if mode == "plan":
    sys.exit(0)

log = open(f"{D}/STRIPPED.jsonl", "a")
n = skipped = 0
for p in plan:
    if p["id"] in done_ids:
        continue
    want = p["new_body"][: -len(MARK)]
    cur = gh_json({"query": READ, "variables": {"id": p["id"]}})["node"].get("body") or ""
    if cur == want:
        log.write(json.dumps({"id": p["id"], "url": p["url"], "status": "already"}) + "\n")
        log.flush()
        continue
    if cur != p["new_body"]:
        print("SKIP (live body is neither marked nor stripped text):", p["url"])
        log.write(json.dumps({"id": p["id"], "url": p["url"], "status": "skipped"}) + "\n")
        log.flush()
        skipped += 1
        continue
    gh_json({"query": MUT[p["kind"]], "variables": {"id": p["id"], "b": want}})
    back = gh_json({"query": READ, "variables": {"id": p["id"]}})["node"].get("body") or ""
    if back != want:
        log.write(json.dumps({"id": p["id"], "url": p["url"], "status": "MISMATCH"}) + "\n")
        log.flush()
        sys.exit(f"MISMATCH after strip: {p['url']}")
    log.write(json.dumps({"id": p["id"], "url": p["url"], "status": "stripped"}) + "\n")
    log.flush()
    n += 1
    time.sleep(1.5)
print("stripped", n, "skipped", skipped)
