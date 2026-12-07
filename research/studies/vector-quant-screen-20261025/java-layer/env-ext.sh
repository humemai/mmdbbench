# env-ext.sh: sourced by run_ab_ext.sh, build-ext-layer.sh, q_time_reopen.sh (bash). The variant of the reopen / update / filter studies (README "Reopen, update and filter studies"): the lucene variant's jars (jvector 4.0.1, the pinned
# engine, lucene-core 10.5.2) with the classes of target-ext/ and its OWN outputs: layer1-out-ext/, layer1-work-ext/. The prepared files of the default and lucene trees are linked in read-only by run_ab_ext.sh.
# env.sh is sourced unchanged; only variables are set around it. Nothing of the queued studies is written.
export L1LUCENE=1
_SC=${SC:-$HOME/build-scratch/vector-quant-screen}
export L1OUT=${L1OUT:-$_SC/layer1-out-ext${L1AD:+-ad$L1AD}} L1WORK=${L1WORK:-$_SC/layer1-work-ext${L1AD:+-ad$L1AD}}   # L1AD (README "Re-pin 2026-10-29"): own trees, the 26.10.2 ones are never written
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
CLS=$JL/target-ext/classes; MANIFEST=MANIFEST-ext.txt
