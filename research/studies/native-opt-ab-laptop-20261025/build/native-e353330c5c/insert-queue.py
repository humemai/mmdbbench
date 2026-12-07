import os, sys
Q = "$REPOS/humemai/arcadedb-embedded-python/.notes/bench/MEASURE-QUEUE.txt"
B = "$BUILD_SCRATCH/native-e353330c5c"
AFTER = "after=any:$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/laptop-night-queue-20261022/state/regression-sweep-888b83c926-laptop-20261027-full@ab.DONE"
new = [
 "# P1, 2026-10-29: local NATIVE wheel of arcadedb-python 4d012f3114 with the ENGINE e353330c5c (#10904, #10920; native CI links released engines only). Steps in " + B + "/0N-*.sh; step 1 (engine install into " + B + "/m2) is done. Compile needs ~14 GB: after the sweep top-up. Output: " + B + "/dist/*.whl",
 f"native-e353330c5c-image | 0 | 14 | 16 | 8-15 | bash {B}/02-native-image.sh > {B}/logs/02-queue.out 2>&1 | {AFTER}",
 f"native-e353330c5c-wheel | 0 | 2 | 4 | 8-15 | bash {B}/03-wheel.sh > {B}/logs/03-queue.out 2>&1 | {AFTER}",
 f"native-e353330c5c-verify | 0 | 2 | 4 | 8-15 | bash {B}/04-verify.sh > {B}/logs/04-queue.out 2>&1 | {AFTER}",
]
lines = open(Q).read().split("\n")
assert lines[-1] == ""
body = lines[:-1]
idx = [i for i, l in enumerate(body) if l.startswith("v10904-pq-")]
assert idx, "no v10904-pq- line"
i = idx[0]
# keep a comment directly above that line with it? insert before the line itself (the user's instruction)
out = body[:i] + new + body[i:]
assert len(out) == len(body) + 4
assert [l for l in out if l not in new] == body
open(Q + ".new", "w").write("\n".join(out) + "\n")
assert sum(1 for _ in open(Q + ".new")) == len(body) + 4
print("inserted at", i + 1, "lines", len(body), "->", len(out))
