# sourced by jars.sh and run.sh, read as text by make_comment.py: the three commits of this verification (ArcadeData/arcadedb), 2026-11-02.
# PRE    = c92aafe785, the parent of the #11006 merge 2940064d75 (the pre-#11006 baseline that ab1536.sh of issue-128d-20261030 compared against). Jars exist (jars-c92aafe785).
# PARENT = bc35db341d, the base of PR #11103 (main after #11006, without the #11071 fix; ahead of 2940064d75 by 56 commits). Jars exist (verify-10863, verify-11100).
# HEAD   = a9b4a017df, the PR head when this was written (the PR was still open): two commits, 4fcdeb36e0 (the whole change) then a9b4a017df (review fixes, 2026-11-01 16:09Z).
#          If lvca pushes again, change HEAD here, rerun jars.sh, and change the after=any: file name of the queue lines. After the merge, set HEAD to the squash commit.
PRE=c92aafe785aa96b91a429fe41a9f8a94c564d04e
PARENT=bc35db341dbcb27b959d8143437cf6957c06f29d
HEAD=9708e8d7e2ac44eda8ef7833f6df64b1ea97a4fd   # 2026-11-02 02:xx: head moved twice (46b0fb5999 caps the search cache capacity per cache: part of #11071); was a9b4a017df
# 2026-11-02 02:37 KST pin kept after review: the PR head moved to 6c77252dc9 (b6601cedc4 adds a // NOPMD comment to EdgeBucketMask; 6c77252dc9 classifies ensureLabelTypes() for the subquery cache and native metadata, the #11105 CI fix). Neither touches the vector path; the comment names 9708e8d7e2 as measured and the newer head.
PR_COMMITS="4fcdeb36e0 a9b4a017df"
