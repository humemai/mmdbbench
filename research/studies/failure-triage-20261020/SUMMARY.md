# Failure triage of the 26.10.1 pass (2026-10-20)

REMOVE WHEN: DECISIONS #192 is decided and its repair stage has landed.

Source: a read-only copy of mini's `runs_page_d36b4ca3a.jsonl` (`rows-20261020.jsonl`, 1,179 rows, scp on 2026-10-20), read with `triage.py`. 36 rows carry an error, in 28 lane/arm/scale cells. Limits: rows of stages not yet landed in that file are not here, and the error field holds the tail of the output only.

The rule and the classification are DECISIONS #192. Repairs: Chroma dense (our `overrides.py` shadowed chromadb's `overrides`, reproduced in `dbbench:dense`) and Memgraph dense deep10m (`storage_access_timeout_sec` 1 s by default, read from `SHOW CONFIG` on the pinned 3.13.1 image). Fix: PR humemai/arcadedb-embedded-python#345. Stage draft: `stages-draft/qR17-repair-344.sh`.
