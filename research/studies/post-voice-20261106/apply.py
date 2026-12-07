"""apply.py MODE: the rewrite of the author's own posts to first person singular.
  plan    build PLAN.json from proposals.json and decisions-*.json (review items use the agents' keep indexes; MANUAL items are skipped and listed), verify every change with transform.verify,
          write PLAN.json and DIFFS.txt (changed words with context, for reading), print counts. Writes nothing to GitHub.
  sample  print N random planned edits as before/after windows (N=20), read-only.
  apply   for each planned edit not yet done (DONE.jsonl): check the post is unchanged since the inventory (body and title equal to the original), edit it with the GitHub GraphQL mutation for its kind,
          re-read it and check it equals the expected text exactly, log it. Paced; backs off on a rate limit. Stops at the first mismatch.
Edited bodies end with a one-line marker (the author's rule for edits of posts: mark the edit at its end); titles carry no marker."""
import glob
import json
import os
import random
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from transform import propose, verify, windows  # noqa: E402

D = os.path.expanduser("~/build-scratch/post-voice")
MARK = "\n\n_Edited 2026-11-06: first-person wording only, no other change._"
OVERRIDES = [("DC_kwDOF6e2dM4BKFJM", "body", {0}), ("DC_kwDOF6e2dM4BKFiC", "body", {2})]
mode = sys.argv[1] if len(sys.argv) > 1 else "plan"

MUT = {
    "issue": ("mutation($id:ID!,$t:String,$b:String){updateIssue(input:{id:$id,title:$t,body:$b}){issue{id}}}", {"id": "id", "t": "title", "b": "body"}),
    "pr": ("mutation($id:ID!,$t:String,$b:String){updatePullRequest(input:{pullRequestId:$id,title:$t,body:$b}){pullRequest{id}}}", {"id": "id", "t": "title", "b": "body"}),
    "issue_comment": ("mutation($id:ID!,$b:String!){updateIssueComment(input:{id:$id,body:$b}){issueComment{id}}}", {"id": "id", "b": "body"}),
    "discussion": ("mutation($id:ID!,$t:String,$b:String){updateDiscussion(input:{discussionId:$id,title:$t,body:$b}){discussion{id}}}", {"id": "id", "t": "title", "b": "body"}),
    "discussion_comment": ("mutation($id:ID!,$b:String!){updateDiscussionComment(input:{commentId:$id,body:$b}){comment{id}}}", {"id": "id", "b": "body"}),
}
READ = "query($id:ID!){node(id:$id){__typename ... on Issue{title body} ... on PullRequest{title body} ... on IssueComment{body} ... on Discussion{title body} ... on DiscussionComment{body}}}"


def gh_json(payload):
    for attempt in range(4):
        p = "/tmp/claude-1000/post-voice-req.json"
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
        low = err.lower()
        if "rate limit" in low or "abuse" in low or "secondary" in low:
            time.sleep(60 * (attempt + 1))
            continue
        if "something went wrong" in low or "timeout" in low or "502" in low or "503" in low or "504" in low:  # a transient server error: back off and retry
            time.sleep(15 * (attempt + 1))
            continue
        raise RuntimeError(err)
    raise RuntimeError("rate limit persisted")


def build_plan():
    rows = json.load(open(f"{D}/proposals.json"))
    dec, idx = {}, {}
    for f in sorted(glob.glob(f"{D}/decisions-*.json")):
        dec.update(json.load(open(f)))
    for f in sorted(glob.glob(f"{D}/review-*.index.json")):
        idx.update(json.load(open(f)))
    # a keep decided by an agent that the owner's rule overrides: the author proposes something himself ("we could go in three steps" -> "I could"), so the plural goes
    for rid, field, drop in OVERRIDES:
        if rid in dec:
            dec[rid][field] = [i for i in dec[rid].get(field, []) if i not in drop]
    for rid, occ in idx.items():
        d = dec.get(rid)
        if d is None:
            continue
        for field in ("title", "body"):
            for i in d.get(field, []):
                if i not in occ.get(field, []):
                    sys.exit(f"decision for {rid} keeps {field}[{i}] which does not exist")
    plan, manual, bad, missing = [], [], [], []
    for r in rows:
        title, body = r["title"] or "", r["body"]
        if r["class"] == "review":
            d = dec.get(r["id"])
            if d is None:
                missing.append(r["id"])
                continue
            if d.get("manual"):
                manual.append((r["id"], r["url"], d["manual"]))
                continue
            nt, _ = propose(title, d.get("title", [])) if title else (title, [])
            nb, _ = propose(body, d.get("body", []))
        else:
            nt, nb = r["new_title"], r["new_body"]
        if nt == title and nb == body:
            continue
        ok1, w1 = verify(title, nt) if title else (True, "ok")
        ok2, w2 = verify(body, nb)
        if not (ok1 and ok2):
            bad.append((r["id"], r["url"], w1 if not ok1 else w2))
            continue
        final_body = nb + MARK if nb != body else body
        plan.append({"id": r["id"], "kind": r["kind"], "repo": r["repo"], "url": r["url"], "old_title": r["title"], "old_body": body, "new_title": nt if title else r["title"], "new_body": final_body})
    return plan, manual, bad, missing


def diffs(plan):
    out = []
    for p in plan:
        out.append(f"## {p['kind']} {p['url']}")
        for field in ("title", "body"):
            old, new = (p["old_title"] or "", p["new_title"] or "") if field == "title" else (p["old_body"], p["new_body"])
            if old == new:
                continue
            ow, nw = old.split(), new.split()
            for x, y in zip(ow, nw):
                if x != y:
                    out.append(f"  {field}: {x} -> {y}")
    return "\n".join(out)


if mode == "plan":
    plan, manual, bad, missing = build_plan()
    json.dump(plan, open(f"{D}/PLAN.json", "w"))
    open(f"{D}/DIFFS.txt", "w").write(diffs(plan))
    json.dump(manual, open(f"{D}/MANUAL.json", "w"), indent=1)
    from collections import Counter
    print(f"planned edits: {len(plan)} {dict(Counter(p['kind'] for p in plan))}; manual (skipped): {len(manual)}; verify failures: {len(bad)}; no decision yet: {len(missing)}")
    for b in bad[:5]:
        print("  BAD", b)
elif mode == "sample":
    plan = json.load(open(f"{D}/PLAN.json"))
    random.seed(11)
    for p in random.sample(plan, min(20, len(plan))):
        old = p["old_body"]
        ws = windows(old, 70)
        print(f"- {p['kind']} {p['url'].split('/')[-1]} {p['repo']}")
        for w in ws[:2]:
            print("    ", w["ctx"])
elif mode == "apply":
    plan = json.load(open(f"{D}/PLAN.json"))
    done = set()
    if os.path.exists(f"{D}/DONE.jsonl"):
        done = {json.loads(l)["id"] for l in open(f"{D}/DONE.jsonl")}
    log = open(f"{D}/DONE.jsonl", "a")
    n = 0
    for p in plan:
        if p["id"] in done:
            continue
        cur = gh_json({"query": READ, "variables": {"id": p["id"]}})["node"]
        if (cur.get("body") or "") == p["new_body"] and ("title" not in cur or (cur["title"] or "") == (p["new_title"] or "")):
            # the intended text is already there (an earlier mutation landed although GitHub answered with an error): count it as done
            log.write(json.dumps({"id": p["id"], "url": p["url"], "status": "edited"}) + "\n")
            log.flush()
            continue
        if (cur.get("body") or "") != p["old_body"] or ("title" in cur and (cur["title"] or "") != (p["old_title"] or "")):
            log.write(json.dumps({"id": p["id"], "url": p["url"], "status": "changed-upstream-skipped"}) + "\n")
            log.flush()
            continue
        q, keys = MUT[p["kind"]]
        vars_ = {k: p[v if v != "title" else "new_title"] if v == "title" else (p["new_body"] if v == "body" else p[v]) for k, v in keys.items()}
        gh_json({"query": q, "variables": vars_})
        back = gh_json({"query": READ, "variables": {"id": p["id"]}})["node"]
        if (back.get("body") or "") != p["new_body"] or ("title" in back and (back["title"] or "") != (p["new_title"] or "")):
            log.write(json.dumps({"id": p["id"], "url": p["url"], "status": "MISMATCH"}) + "\n")
            log.flush()
            sys.exit(f"MISMATCH after edit: {p['url']}")
        log.write(json.dumps({"id": p["id"], "url": p["url"], "status": "edited"}) + "\n")
        log.flush()
        n += 1
        time.sleep(1.5)
    print("edited", n)
