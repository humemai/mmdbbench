# #9021, Gremlin index step: NOT fixed by PR #9126 (private note, not a reply)

The comment candidate `../hunt-gremlin-20261004/comment-candidate-9021-gremlin.md` (Gremlin `has()` push-down through
`ArcadeFilterByIndexStep` passes the truncated bound to the index) is still open after the #9126 merge.

`Repro1.java` from the Gremlin hunt, unchanged, on Temurin 25 (+compact headers) and 21:

| build | index vs scan comparisons that differ (of 33) |
|---|---|
| main 0bb737d458 (before) | 15 |
| main 2e09816904 (#9126, #9127, #9156 merged) | 15 |
| main 422a5f6e9c (+ #9129) | 15 |

The 33 comparison lines are identical across the three builds (e.g. INTEGER `has('x', lt(29.5))` index [-1, 0, 1, 28] vs scan
[-1, 0, 1, 28, 29]; `gt(-0.5)` misses 0; LONG and SHORT the same). The only line of the program that changed is the SQL
control, `x < 29.5` on the indexed INTEGER type, now [-1, 0, 1, 28, 29] (was [-1, 0, 1, 28]), i.e. the SQL half of #9021 is fixed.
PR #9126's coverage table lists SQL, openCypher, and the fluent select() only; Gremlin is not in it. PR #9157 (Gremlin fixes,
merged) does not touch `ArcadeFilterByIndexStep`.

Outputs: out/Repro1.{before,after,after422a}-{25,21}.txt. Decision for the user: post the candidate as a separate comment on
#9021 (it is closed) or file it as its own issue; it is not in reply-9021.md.
