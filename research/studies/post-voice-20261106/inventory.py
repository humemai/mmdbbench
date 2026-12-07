"""inventory.py OUT.json: read-only dump of everything the GitHub user tae898 authored (issues, pull requests, issue and PR conversation comments, discussions, discussion comments) with id, kind, url, repo, createdAt, title, body.
Prints counts by kind and by month, and how many contain the first-person-plural words we, our, ours, ourselves, us (outside code spans, fences and quote lines). Writes nothing to GitHub."""
import json
import re
import subprocess
import sys
from collections import Counter

OUT = sys.argv[1]
USER = "tae898"
FIELDS = {
    "issue": ("issues", "id title body url createdAt repository{nameWithOwner}"),
    "pr": ("pullRequests", "id title body url createdAt repository{nameWithOwner}"),
    "issue_comment": ("issueComments", "id body url createdAt issue{repository{nameWithOwner}}"),
    "discussion": ("repositoryDiscussions", "id title body url createdAt repository{nameWithOwner}"),
    "discussion_comment": ("repositoryDiscussionComments", "id body url createdAt discussion{repository{nameWithOwner}}"),
}


def gql(query, after):
    cmd = ["gh", "api", "graphql", "-f", f"query={query}"]
    if after:
        cmd += ["-f", f"after={after}"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"gh failed: {r.stderr[:300]}")
    return json.loads(r.stdout)


items = []
for kind, (conn, fields) in FIELDS.items():
    after = None
    while True:
        q = ('query($after:String){user(login:"%s"){%s(first:100, after:$after){pageInfo{hasNextPage endCursor} nodes{%s}}}}' % (USER, conn, fields))
        d = gql(q, after)["data"]["user"][conn]
        for n in d["nodes"]:
            repo = (n.get("repository") or (n.get("issue") or {}).get("repository") or (n.get("discussion") or {}).get("repository") or {}).get("nameWithOwner", "?")
            items.append({"kind": kind, "id": n["id"], "url": n["url"], "repo": repo, "createdAt": n["createdAt"], "title": n.get("title"), "body": n.get("body") or ""})
        if not d["pageInfo"]["hasNextPage"]:
            break
        after = d["pageInfo"]["endCursor"]
json.dump(items, open(OUT, "w"))

PRON = re.compile(r"\b(we|we're|we've|we'll|we'd|our|ours|ourselves|us|let's)\b", re.I)


def strip_protected(text):
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"`[^`\n]*`", " ", text)
    text = "\n".join(l for l in text.split("\n") if not l.lstrip().startswith(">"))
    return re.sub(r"https?://\S+", " ", text)


def has_pron(it):
    return bool(PRON.search(strip_protected((it["title"] or "") + "\n" + it["body"])))


print(f"total {len(items)} items; with first-person-plural words: {sum(has_pron(i) for i in items)}")
print("by kind (all / with pronouns):")
for k in FIELDS:
    a = [i for i in items if i["kind"] == k]
    print(f"  {k:20s} {len(a):5d} / {sum(has_pron(i) for i in a):5d}")
print("by month (with pronouns):", dict(sorted(Counter(i["createdAt"][:7] for i in items if has_pron(i)).items())))
print("by repo (with pronouns, top 12):", Counter(i["repo"] for i in items if has_pron(i)).most_common(12))
