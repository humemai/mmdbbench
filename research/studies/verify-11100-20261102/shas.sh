# sourced by jars.sh and run.sh, read as text by make_comment.py: the two commits of this verification (ArcadeData/arcadedb).
# PARENT = base of PR #11100 = main at 2026-11-02 (bc35db341d, 2026-11-01 10:47Z); the PR is ONE commit on top of it, so base, parent and merge-base are the same commit.
# HEAD = the PR head 46454bba32 (branch fix/11099-vector-rebuild-racing-writes), PR still open when this was written. If lvca force-pushes, change HEAD here and rerun jars.sh.
PARENT=bc35db341dbcb27b959d8143437cf6957c06f29d
HEAD=1627e44cdabb8db86cbc4fea2c7cf478fbd370ed   # 2026-11-02 01:3x: the PR head moved (second commit: aborted commit replay lifts tombstones); was 46454bba32
