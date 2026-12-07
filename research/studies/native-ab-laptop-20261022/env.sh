# sourced by run_one.sh / run_ab.sh / dry.sh. REMOVE WHEN: the native-ab-laptop study (README in this folder) is finished and its figure is in the report.
WHEEL_JVM=$HOME/repos/humemai/arcadedb-embedded-python/benchmarks/experiments/docker-wheels/arcadedb_embedded-26.10.2-cp312-cp312-manylinux_2_34_x86_64.whl   # A: release 26.10.2, JPype bridge
WHEEL_NATIVE=$HOME/build-scratch/native-wheel-preview/dist/arcadedb_embedded_native-26.10.2.dev0-py3-none-manylinux_2_34_x86_64.whl                               # B: preview wheel, GraalVM image, -march=compatibility, engine 26.10.2
PYV=3.12
ISOLATE_ARGS="-Xmx4g"        # JPype start_jvm default is -Xmx4g; the same cap for the native isolate (the wheel's own default is not used: equal heaps)
NP=2.5.0                     # numpy pinned for both arms; JPype1 for arm A only (the native wheel has no JPype and needs none)
JP=1.7.1
ALIAS=$H/alias               # sitecustomize.py: import arcadedb_embedded returns the installed arcadedb_native (copy of ../native-preview-20261022/alias)
export BENCH_WORK=$HOME/build-scratch/native-ab-laptop-work
