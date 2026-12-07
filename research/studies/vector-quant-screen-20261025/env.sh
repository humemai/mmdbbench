# env.sh: sourced by the scripts of this folder (bash). Laptop only; nothing here touches mini.
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
SC=${SC:-$HOME/build-scratch/vector-quant-screen}            # big files: disk, not /tmp (RAM)
DATA=$SC/data; WORK=$SC/work; CLASSES=$SC/classes
export UV_PROJECT_ENVIRONMENT=${UV_PROJECT_ENVIRONMENT:-$SC/venv}   # project interface only: uv run --frozen (pyproject.toml + uv.lock pin the wheel and its sha256)
mkdir -p "$SC" "$DATA" "$WORK" "$CLASSES"
py() { (cd "$HERE" && exec uv run --project "$HERE" --frozen python "$@"); }
# the jars of the wheel under test: the Java harness runs the SAME jvector 4.0.1 the engine ships
jars_dir() { py -c 'import os, arcadedb_embedded as a; print(os.path.join(os.path.dirname(a.__file__), "jars"))'; }
jcp() { local d; d=$(jars_dir) || return 1; local j out=; for j in jvector-4.0.1 agrona-1.20.0 slf4j-api-2.0.20 slf4j-jdk14-2.0.20 lz4-java-1.12.0; do [ -e "$d/$j.jar" ] || { echo "missing $d/$j.jar" >&2; return 1; }; out="$out:$d/$j.jar"; done; echo "${out#:}"; }
# the engine's JVM flags that matter for jvector: Panama vector provider (bindings audit S3 / OK list)
JFLAGS=(--add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED)
