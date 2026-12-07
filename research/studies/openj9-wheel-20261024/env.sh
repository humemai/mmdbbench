# sourced by run_one.sh / run_all.sh (study: openj9-wheel-20261024, see README)
OJ=$HOME/build-scratch/openj9
WHEEL_TEM=$HOME/repos/humemai/arcadedb-embedded-python/benchmarks/experiments/docker-wheels/arcadedb_embedded-26.10.2-cp312-cp312-manylinux_2_34_x86_64.whl   # published 26.10.2 JVM wheel, Temurin jlink JRE
WHEEL_SEM=$OJ/wheels/arcadedb_embedded-26.10.2-cp312-cp312-manylinux_2_34_x86_64.whl                                                                           # same wheel, jre/ replaced by a jlink of Semeru open 25.0.4.15 (make_semeru_wheel.sh)
WHEEL_NATIVE=$OJ/dl/native/arcadedb_embedded_native-26.10.2.dev1-py3-none-manylinux_2_34_x86_64.whl                                                             # PyPI arcadedb-embedded-native 26.10.2.dev1 (sha256 b9a48695...)
PYV=3.12; NP=2.5.0; JP=1.7.1
SCC_DIR=$OJ/scc                                                  # OpenJ9 shared class cache directory (arm C)
export BENCH_WORK=$OJ/work
CPUS=4,5,8-15                                                    # never 6,7
