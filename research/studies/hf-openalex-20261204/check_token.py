#!/usr/bin/env python3
"""Fail clearly unless the mini's own Hugging Face token can write to the target repo. Prints the account name and role, never the token.
Run: check_token.py REPO_ID"""
import sys
from huggingface_hub import HfApi

repo = sys.argv[1]
owner = repo.split("/")[0]
api = HfApi()
try:
    who = api.whoami()
except Exception as e:
    print(f"FAIL whoami: {type(e).__name__}: {str(e)[:200]} (is ~/.cache/huggingface/token present and valid?)")
    sys.exit(4)
name = who.get("name")
tok = who.get("auth", {}).get("accessToken", {})
role = tok.get("role")
print(f"token account: {name}, role: {role}")
write = False
if role in ("write", "admin"):
    write = True
elif role == "fineGrained":
    for sc in tok.get("fineGrained", {}).get("scoped", []):
        ent = sc.get("entity", {})
        if ent.get("name") in (owner, repo) and "repo.write" in sc.get("permissions", []):
            write = True
if not write:
    print(f"FAIL the token (account {name}, role {role}) cannot be shown to write to {repo}; it needs write access to {repo} (a write token of {owner}, or a fine-grained one scoped to {owner}/{repo.split('/')[1]})")
    sys.exit(4)
try:
    info = api.dataset_info(repo)
except Exception as e:
    print(f"FAIL the repo {repo} cannot be read with this token: {type(e).__name__}: {str(e)[:200]}")
    sys.exit(4)
if not info.private:
    print(f"FAIL {repo} is public; this kit uploads to a PRIVATE repo only (the owner flips it public after verification)")
    sys.exit(4)
print(f"ok: {repo} exists, is private, and the token can write")
