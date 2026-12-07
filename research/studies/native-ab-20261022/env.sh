# sourced by run_one.sh / run_ab.sh / dry.sh. REMOVE WHEN: the native-ab study (README in this folder) is finished and its figure is in the report.
PIN=$HOME/build-scratch/native-ab/20261022          # pinned native build: lib/ (libarcadedb.so + libjvector) and glue/ (arcadedb_embedded, git archive of native-spike de5844aea0)
WHEEL_JPYPE=$HOME/build-scratch/wheel-26.10.2-keep/arcadedb_embedded-26.10.2-cp312-cp312-manylinux_2_34_x86_64.whl   # engine jar identical (sha256) to the one inside libarcadedb.so
PYV=3.12
ISOLATE_ARGS="-Xmx4g"                                # JPype start_jvm default is -Xmx4g; same cap for the native isolate
NP=2.5.0                                             # numpy and JPype1 pinned for both arms (resolved 2026-10-22, uv --offline afterwards)
JP=1.7.1
