
## 2026-12-01: loop bug fixed after round 14

`analyse()` did not declare `k` local, so it overwrote the round counter of the extension loop: a JDK that still lacked 10 clean pairs after rounds 13 and 14 looped without running a new round. Fixed with `local ... k f ext` (run_ab.sh e543368a -> fea880e1, SHA256SUMS updated). The measuring code and the rules are unchanged; rounds 0..14 were run by the old script and stay. Stopped with the lane kill switch at 18:31 KST, then resumed.
