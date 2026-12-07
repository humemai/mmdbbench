# sourced by build.sh, run_ab.sh, score.py's helpers. REMOVE WHEN: the upstream PRs #10682 and #10681 are merged or withdrawn (engine-alloc-prs-ab-laptop-20261026, README in this folder).
REPO=$HOME/repos/humemai/arcadedb-embedded-python
SW=$H/../regression-sweep-66e6cadca0-20261021            # the laptop sweeps' own run1.sh (docker, javac + java, cores from $CORES)
RUN1=$SW/run1.sh
[ "${NIGHT_DRY:-0}" = 1 ] && [ -n "${RUN1_DRY:-}" ] && RUN1=$RUN1_DRY   # dry runs only (dry.sh): a copy of run1.sh without its wait on the .laptop-quiet flag, which quiet_build itself raises for the dry job
PROG=$H/LsmScanAlloc.java
TEMPLATE_LIB=${TEMPLATE_LIB:-$HOME/build-scratch/jars-66e6cadca0/arcadedb-lib}   # a built library = this lib with its engine jar replaced by the one built here (same lineage, 26.11.1-SNAPSHOT)
LIBROOT=$HOME/build-scratch/uf-lib
NOISE=$HOME/build-scratch/laptop_noise.jsonl
libdir() { local d; for d in "$LIBROOT/$1/arcadedb-lib" "$HOME/build-scratch/jars-$1/arcadedb-lib"; do [ -d "$d" ] && { echo "$d"; return 0; }; done; return 1; }
arm_sha() { awk -F'\t' -v a="$1" '$1==a {print $2}' "$H/pairs.txt"; }   # arm letter A B C D -> sha10 (Z = A again)
