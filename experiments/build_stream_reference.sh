#!/usr/bin/env bash
# Build the offline 10M reference generator from an existing Streaming Vector Bench clone.
set -euo pipefail
unset CDPATH

if [[ $# != 2 || $2 == - ]]; then
    printf '%s\n' "Usage: bash $0 SVB_CLONE NEW_DIRECTORY" >&2
    exit 2
fi
export RUSTUP_TOOLCHAIN=1.101.0
rev=9dae2df157ba6e02f3f6c6ef98dccc354614b80f
mkdir -- "$2"
git -C "$1" archive "$rev" driver | tar -xf - -C "$2"
cp -- "$(dirname -- "$0")/streaming_vector/trace_counts.rs" "$2/trace_counts.rs"
cp -- "$(dirname -- "$0")/streaming_vector/check_live_ids.rs" "$2/check_live_ids.rs"
cd -- "$2"
rustc --edition 2024 -O --crate-name vector_stream --crate-type lib driver/stream-common/src/lib.rs -o libvector_stream.rlib
rustc --edition 2024 -O trace_counts.rs --extern vector_stream=libvector_stream.rlib -o trace-counts
rustc --edition 2024 --test check_live_ids.rs --extern vector_stream=libvector_stream.rlib -o test-live-ids
./test-live-ids
rustc --edition 2024 -O check_live_ids.rs --extern vector_stream=libvector_stream.rlib -o check-live-ids
uv run --no-project python - <<'PY'
from pathlib import Path

source = Path("driver/src/truth.rs")
text = source.read_text()
# Keep the original routine for the upstream test that compares the two implementations.
for old, new in (
    ("dot, exact, read_queries};", "dot, read_queries};"),
    ("let want = exact(&Bin::open", "let want = vector_stream::data::exact(&Bin::open"),
    ("for q in exact(&bin, &qs, live, l2) {", "for q in exact_blocks(&bin, &qs, live, l2) {"),
):
    if text.count(old) != 1:
        raise SystemExit(f"unexpected generator source at {old!r}")
    text = text.replace(old, new)
source.write_text(text)
PY
cd driver
export CARGO_TARGET_DIR="$PWD/target"
target=$(rustc -vV | sed -n 's/^host: //p')
test -n "$target"
cargo test --locked --release --jobs 2 --target "$target" --bin streaming-bench truth::
cargo build --locked --release --jobs 2 --target "$target"
cp "target/$target/release/streaming-bench" ../reference-generator
