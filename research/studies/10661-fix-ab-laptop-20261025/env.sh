# sourced by build.sh, run_ab.sh. REMOVE WHEN: the upstream PR for #10661 is merged or withdrawn (README in this folder).
REPO=$HOME/repos/humemai/arcadedb-embedded-python
SW=$H/../regression-sweep-66e6cadca0-20261021            # the laptop sweeps' own run1.sh (docker, javac + java, cores from $CORES) and ab_jsonl.py (A = "old", B = "new")
RUN1=$SW/run1.sh; AJ=$SW/ab_jsonl.py
PROG=$H/PendingInsertGC.java; PROG_ARGS="600000 10000"
TEMPLATE_LIB=${TEMPLATE_LIB:-$HOME/build-scratch/jars-66e6cadca0/arcadedb-lib}   # a built library = this lib with its engine jar replaced by the one built here (same lineage, 26.11.1-SNAPSHOT)
LIBROOT=$HOME/build-scratch/uf-lib
NOISE=$HOME/build-scratch/laptop_noise.jsonl
libdir() { local d; for d in "$LIBROOT/$1/arcadedb-lib" "$HOME/build-scratch/jars-$1/arcadedb-lib"; do [ -d "$d" ] && { echo "$d"; return 0; }; done; return 1; }
pair_shas() { awk -F'\t' -v p="$1" '$1==p {print $2, $3}' "$H/pairs.txt"; }
