<!-- REMOVE WHEN: humemai/tiervec#169 is closed. PRIVATE (this notes repository has no remote). Written 2026-11-29 KST before any run of this kit on the benchmark host. -->
# vkern169b: does a cheaper fixed lane order remove the cost of tiervec#105

`PREREG-comment-169b.md` is the posted set of rules (arms, verdicts, decision) and is what decides; posted as tiervec#169 comment 7257738225 (2026-11-29T14:59:54Z), before any timed run. Draft PR tiervec#214. This file adds what the post leaves out: host, pins, and the state of the kit. Everything it does not restate is as in `../vkern169-20261128/PREREG.md` sections 4 to 7 (workloads, rounds, estimator, verdict limits, validity, smoke), unchanged.

## Pins and arms

| arm | code | VKern.class sha256 (javac 21.0.12) |
| --- | --- | --- |
| A | tiervec `cbc3be7ecee5560d2d79b2786fc9905f789217c3`, `src/main` | `57b7df3f…` (as in the first study) |
| B | `src/main` of `9128fa7c66c388c296d93337ad673a9bffb6109c` with `VKern.java` of `e17a9d0e31f0577ba79a50d59723601ef3cc9559` | `d1ed84f6…` |
| Z | A again | as A |

Against the kit of the first study only these differ: `src/after/.../VKern.java`, `config.env` (VK_COMMIT_AFTER and its comment), one title line of `report.py`, this file, the comment file, and `SHA256SUMS`. `run_ab.sh`, `study.py`, `compile.sh`, `harness/`, and `src/before` are byte for byte the same. `sizing.py` and its output are the old ones.

Host settings, JDK paths, lane, throttle limit, deadline, and labels (`smoke`, `main`, `main-r2`): as before. The throwaway text in `run_ab.sh` still names #105; the arms are the ones above.

## Run

Folder on the mini `~/humem-drill/repros/vkern169b-20261129`. Tower claims: `host=mini`, `lane=compare1`, `cell_class=compute`, `memory_gb=4`, issue `humemai/tiervec#169`; `smoke` first, then `main` with `after` the smoke. Beside it: the same restriction as for the first study (no other lane job beside it where another registration asks for that).

## Checks on the laptop (nothing timed, no figure read)

- `compile.sh` with JDK 21.0.12: A and B differ in `VKern.class` only.
- KernMicro at tiny sizes, JDK 21.0.12 and 25.0.5, arms A, B of this kit and B of the first kit: all `END ok`, 8 lanes, vector kernels; the `dot` and `l2` BITS of this B equal those of #105 in every cell and do not change within a run; A on JDK 25 changes bits between first and warm calls (#104).
- Found: every `dotq8` BITS value is `00000000` (the xor over the calls cancels), in this kit and the first one. The check that arm B keeps its bits is empty for dotQ8. Not changed, so the harness stays the same; `VKernFixedOrderTest` covers dotQ8.
- `bash -n`, `compile()`, pyflakes on `study.py` and `report.py`; stand-in dry runs of `run_ab.sh` (`VK_DRYRUN=1`): smoke, a clean study, and an injected cost all exit 0, the last with COST verdicts.

**Not tested:** the host checks of `run_ab.sh` and anything timed. The smoke covers them.

## Screen that chose the shape (never a result)

`../vkern169b-screen-20261129/`: the generator of the variants, the scripts, and the raw output of a rough run on the laptop beside other work. It chose between shapes. No figure from it is posted.
