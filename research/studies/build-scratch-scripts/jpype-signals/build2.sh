#!/bin/bash
# usage: build2.sh <name> <srcdir>   builds an editable JPype into $BUILD_SCRATCH/jpype-signals/venv-<name> on cores 12-15
set -euo pipefail
name=$1; src=$2
B=$BUILD_SCRATCH/jpype-signals
export JAVA_HOME=~/wt-sigint-env/jdks/temurin21
export PATH=$JAVA_HOME/bin:~/wt-sigint-env/apache-ant-1.10.15/bin:$PATH
export CMAKE_BUILD_PARALLEL_LEVEL=4
cd "$B"
rm -rf "$B/venv-$name"
uv venv --python 3.12 "$B/venv-$name"
cd "$src"
# a root-level org.jpype.jar is used as a cache by CMake: never keep a stale one
rm -f "$src/org.jpype.jar"
taskset -c 12-15 uv pip install --python "$B/venv-$name/bin/python" -e ".[tests]" -v
taskset -c 12-15 uv pip install --python "$B/venv-$name/bin/python" pytest numpy typing_extensions jedi==0.18.0 pytest-timeout
echo BUILD-DONE $name $(git rev-parse HEAD)
