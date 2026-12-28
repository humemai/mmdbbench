# SQLite exact search reference

This is an untimed correctness check for [#895](https://github.com/humemai/mmdbbench/issues/895) using the [pinned SVB C ABI](https://github.com/humemai/streaming-vector-bench/blob/9dae2df157ba6e02f3f6c6ef98dccc354614b80f/include/bakeoff.h). The reference uses an exact SQL scan with a C distance function. The separate `vec1` lane uses a vector index.

Each handle opens a fresh temporary SQLite database. SQLite stores the original float32 vectors as BLOBs, with a primary key for each live ID. A bulk build commits as one transaction. Each insert, same-ID update, or delete finishes its own SQL statement before returning. Search ranks the live rows by squared L2 or cosine distance, breaking ties by ID. Tagged search applies its SQL predicate before the limit.

The adapter uses one calling thread per operation and a single fixed effort. SQLite may keep the temporary database in memory. Closing the handle discards it. Save and load are unsupported, so the driver's conformance test skips them. This smoke covers visibility within one handle. It leaves durability, concurrent sessions, and the full study to the [database protocol](../../docs/streaming-vector.md).

## Run the checks

From the repository root, set `svb` to a local Streaming Vector Bench clone. Use Bash, a C17 compiler, SQLite development headers and library with JSON support, and Rust 1.101.0 as specified by the [paired study](https://github.com/humemai/streaming-vector-bench/blob/bc4ca8912239d2560fc3d565ef389d217f448554/docs/paired.md). The build uses a fresh directory outside both repositories.

```bash
set -eo pipefail
rev=9dae2df157ba6e02f3f6c6ef98dccc354614b80f
export RUSTUP_TOOLCHAIN=1.101.0
mkdir -p "$HOME/build-scratch"
out=$(mktemp -d "$HOME/build-scratch/mmdb-conformance.XXXXXXXX")
git -C "$svb" archive "$rev" driver include | tar -xf - -C "$out"

src=experiments/streaming_vector
flags=(-std=c17 -Wall -Wextra -Werror -I"$out/include")
cc "${flags[@]}" -fPIC -shared "$src/sqlite_exact.c" -lsqlite3 -lm -o "$out/sqlite_exact.so"
cc "${flags[@]}" "$src/smoke.c" "$out/sqlite_exact.so" -lsqlite3 -lm -o "$out/smoke"
"$out/smoke"

(cd "$out/driver" && CARGO_TARGET_DIR="$PWD/target" cargo build --locked --jobs 2)
"$out/driver/target/debug/streaming-bench" conformance \
    --adapter "$out/sqlite_exact.so" --work "$out/check"
```

The independent smoke checks exact IDs and distances after each write, rollback of a duplicate batch, vector ownership, tag preservation on update, and tag replacement on ID reuse. It also checks the SQLite row-size limit, the ABI's ID range below 2^63, and tie-breaking at the returned float32 precision. The capability version identifies the SQLite headers used to build the adapter. The driver additionally checks synthetic vectors of unequal lengths, bad arguments, isolation between handles, and searches interleaved with writes.
