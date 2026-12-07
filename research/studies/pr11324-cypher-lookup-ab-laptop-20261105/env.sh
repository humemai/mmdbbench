# shellcheck shell=bash
# env.sh: sourced by identity.sh and dry.sh of pr11324-cypher-lookup-ab-laptop-20261105 (bash; laptop only). run_ab.sh reads the same two commits from points.tsv.
# Verify-on-merge pin: A = first parent of the merge of ArcadeData/arcadedb#11324 (itself the merge of #11319), B = the merge commit. The PR head was bd19cc6c0b9ff5ac6f964e412754b0ae7415741e (one commit).
STUDY=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd); REPROS=$(dirname "$STUDY")
SHA_A=efe93a598d; SHA_B=74536eb676
FULL_A=efe93a598d007d9bb23225ba1dcd4998b088a2ea; FULL_B=74536eb676ea65f8a1d976b0446fdffcd613e6f8
JARS_A=${JARS_A:-$HOME/build-scratch/jars-$SHA_A/arcadedb-lib}; JARS_B=${JARS_B:-$HOME/build-scratch/jars-$SHA_B/arcadedb-lib}
ENGINE_A=$(ls "$JARS_A"/arcadedb-engine-*.jar 2> /dev/null | grep -vE 'sources|tests' | head -1); ENGINE_B=$(ls "$JARS_B"/arcadedb-engine-*.jar 2> /dev/null | grep -vE 'sources|tests' | head -1)
# classes the PR changed (engine/src/main of the PR's file list): their bytes must differ between A and B in the engine jar and be equal in an A/A pair
CHANGED_CLASSES="com/arcadedb/query/opencypher/planner/CypherEagernessAnalyzer.class com/arcadedb/query/opencypher/executor/steps/MatchNodeStep.class com/arcadedb/query/opencypher/executor/CypherExecutionPlan.class"
