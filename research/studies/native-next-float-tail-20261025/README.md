<!-- REMOVE WHEN: PR #521 (arcadedb_n_next_bin) is merged or closed and its numbers are folded into the native result-path decision. No number here goes into public docs. -->
# Do later result batches need the float32 tail? (N-R1, 2026-10-25)

Finding from `../native-result-transport-20261025`: the native wheel sends `float[]` values of 8 or more elements in a binary tail only in the first reply (256 rows, `arcadedb_n_exec` flag 4); `arcadedb_n_next` (2048 rows per batch) sends them as number text, and Python `json.loads` with the object_hook was about half of a wide SELECT (untimed: 77 of 159 ms for 10k rows, 873 of 1,680 ms for 100k rows; 32-float vector).

Change: PR humemai/arcadedb-embedded-python#521 (draft, stacked on #520, which owns the same vector-tail block): new entry point `arcadedb_n_next_bin`, same batch with the float sink; `lib.py` / `NativeResultSet._fill` use it when the library has it (`ARCADEDB_NATIVE_NEXT_BIN=0` switches back to text in the same image).

## Plan (UNTIMED, indicative; no ab.py, no night lock)
- Test first: `bindings/python/tests/test_native_result_transport.py` (vectors bit-exact on first and later batches, 0/3/8/32-float vectors, +/-inf, -0.0, 1e-45, missing vector; plus row-by-row cursor). Passed against the unmodified library before the change (6 tests).
- One image build of the PR branch (`build_nnext.sh`, `XMX=8g`, `NEED_GB=10 JOB_MEM_GB=11`, clean tree, no instrumentation) output `~/build-scratch/native-lib/nnext`.
- `run_nr1.sh`: `wide10k_proj` and `wide100k_proj` of `probe.py` (same passes as the transport study) on three arms, 2 interleaved rounds: the unmodified colstr wheel, the new image with `ARCADEDB_NATIVE_NEXT_BIN=0` (text), the new image with it on (tail). Python for the new arms is the unmodified wheel's Python plus the PR's `lib.py`/`database.py` diff (`prep_python.sh`). Then `digest.py`: sha256 of decoded rows (floats as the 8 bytes of the double) for the unmodified wheel, new image off/on, and the JVM wheel (`~/build-scratch/native-json-transport/main`); must be equal.
- `chain3.sh` runs it all behind the laptop's heavy-job budget: python prep, compile gate, image build, arms, `make_table.py` -> `out/tables.md`. Markers `CHAIN3_DONE` / `CHAIN3_FAILED`; build exit code `~/build-scratch/native-lib/nnext/exit.code`.

## Results
(pending: paste `out/tables.md` when `CHAIN3_DONE` exists; then fill PR #521's description)
