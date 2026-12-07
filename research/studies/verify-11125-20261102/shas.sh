# sourced by jars.sh and run.sh, read as text by make_comment.py: the two commits of this verification (ArcadeData/arcadedb).
# BASE = merge-base of the PR head with upstream main (GitHub compare API main...HEAD, 2026-11-02), which is also the single parent of the PR's one commit.
#        (the PR's "base.sha" field, 814d20f0ca, is main's tip at the last sync, not the merge-base: do not use it)
# HEAD = the PR head a492fb6c36 (branch of lvca's PR #11125), open when this was written. If the PR merges first: HEAD = the merge commit, BASE = its first parent
#        (gh api repos/ArcadeData/arcadedb/commits/<merge> --jq '.parents[0].sha'); then rerun jars.sh. If lvca force-pushes: change HEAD and rerun jars.sh.
BASE=195354fd74528a9bf874cda6d79bb015ab703a60
# 2026-11-02 15:0x KST: lvca pushed 61ad347f68 (review fixes: READ_RECORD per emitted row's bucket, timer write path) on top of a492fb6c36; merge-base unchanged.
HEAD=61ad347f68b96ff6514b25dbdbc938d6c9b90a80
