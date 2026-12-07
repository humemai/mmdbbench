<!-- REMOVE WHEN: #10564 is merged and the MongoDB recheck below is done and commented (or #10562 is closed). -->
# ArcadeData/arcadedb#10562 (MongoDB protocol, stale DatabaseInternal): recheck after #10564

State at 2026-10-22 15:30 KST (read with gh, nothing run):
- #10564 (`fix(#10553, #10522, #10426)`) is OPEN, not merged, head `0a97d82723`, 7 commits, last update 2026-10-22 05:24 UTC; its checks `unit-tests` and `python-e2e-tests` FAILED (`CI Status` FAILURE). No snapshot contains it.
- Upstream main is still `564fcc964f` (2026-10-22 00:32 UTC), the commit the earlier verification used. Nothing to recheck yet.
- #10562 is open with one comment, ours (the drop database + create database trigger, 02:03 UTC); nobody else has commented. #10564 does not cover that trigger (see `../wire-followup-20261022/README.md`, `posted-comment-10562.md`).
- No comment posted by this chore (nothing new to say).

Recheck when #10564 is merged and a snapshot or main contains it: `../wire-followup-20261022/wire.sh` / `wire_clients.py` (restore swap and drop+create, MongoDB client) against the engine jar of that commit (`build_jars.sh`, behind quiet_build.sh); then comment once with the three triggers (restore over a served database, close+open, drop+create) and the result per protocol.
