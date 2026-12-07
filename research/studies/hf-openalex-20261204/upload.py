#!/usr/bin/env python3
"""Resumable upload of the stage to the PRIVATE dataset repo (upload_large_folder keeps its state in stage/.cache). Run: upload.py REPO_ID STAGE_DIR WORKERS"""
import sys
from huggingface_hub import HfApi

repo, stage, workers = sys.argv[1], sys.argv[2], int(sys.argv[3])
api = HfApi()
assert api.dataset_info(repo).private, "refusing: the repo is not private"
api.upload_large_folder(repo_id=repo, repo_type="dataset", folder_path=stage, private=True, num_workers=workers)
print("upload_large_folder returned")
