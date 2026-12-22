cross-model-small-data-20261222: builds the real small set of the cross-model lane (humemai/mmdbbench#794, #335): the first 1,000,000 Caselaw cases (the vector lane's order, 1,536-dimension vectors) joined to the CourtListener citation map (406,285 case-to-case edges), and the oracle (the seeded bindings and the exact answers of CM01 to CM10). Written before any run of it.
It starts nothing timed, loads no database and writes no result of a figure. Its data root and its oracle are the input of the cross_model-data label of the kit of the next small pass (small-pass-20261218, CM_SOURCE_ROOT), which loads and qualifies on them.
A data root of this lane built on 2026-12-19 by the kit cross-model-small-data-20261219 exists on the mini (same generator, same sources, same pins); this kit rebuilds it at the current harness commit and leaves the new root beside it, so the pass reads one root with its own digest.

PUBLIC SOURCES (each is pinned by size and SHA-256 in datasets/manifest.json; fetch_sources.py downloads only what is missing and refuses a file that differs; nothing is replaced)
  caselaw_base_metadata.jsonl      entry caselaw-aux, https://comp21storage.z5.web.core.windows.net/caselaw/single_vector/caselaw_base_metadata.jsonl, 1,301,991,216 bytes, SHA-256 8d5972e2...a866
  caselaw_base_prefix1M.bin        entry caselaw-1536, byte range 0-6144000007 of caselaw_base_embeddings.bin (45.6 GB, same host), 6,144,000,008 bytes, SHA-256 4c6c4a75...5ee7
  caselaw_query_embeddings.bin     entry caselaw-1536, same host, 551,804,936 bytes, SHA-256 ac539cfa...7e13
  caselaw_gt_1M.bin                entry caselaw-1536, same host, 71,849,608 bytes, SHA-256 6a7003cb...5a85 (a cross-check of our answers, never the oracle)
  citation-map-2026-09-30.csv.bz2  entry courtlistener, https://com-courtlistener-storage.s3-us-west-2.amazonaws.com/bulk-data/citation-map-2026-09-30.csv.bz2, 533,110,848 bytes, SHA-256 a992c927...eab
  COLD Cases                       entry cold-cases, Hugging Face harvard-lil/cold-cases at revision 5d8d0d8457ef63b6463af9737da21d3badd924ad, 32 parquet parts of which two columns are read by range request (about 2.8 GB); COLD_DIR names a copy on disk
  edges_1000000.u32                derived: built by experiments/tools/build_caselaw_join.py from the three sources above and compared with the manifest (3,250,280 bytes, SHA-256 659b2cd1...31e7, 406,285 pairs)
Downloads when the host has nothing: 8.6 GB from the two hosts above, plus 2.8 GB of COLD columns, 11.4 GB in all. The vector and metadata files are the vector lane's own (SRC_VECTORS), so a host that runs the vector lane downloads nothing but, at most, the 0.5 GB citation map.
LICENCES: Caselaw text (COLD Cases) CC0 1.0; Caselaw embeddings and auxiliary files CDLA-Permissive-2.0 (big-ann caselaw_dataset.md); CourtListener bulk data free of known copyright restrictions (CC Public Domain Mark).

RESOURCES (untimed claim): 3 cores, 8 GB memory (the builder streams; the oracle holds about 0.5 GB and reads vectors through a memory map in 192 MB chunks), 40 GB free disk (about 16 GB of it written when nothing is on the host, about 2 GB when the sources are there and the data root links the vector file; a copy across file systems adds 6.1 GB). Estimated time: about 0.4 hours with the sources on the host (the run of 2026-12-19 took about 3 minutes for the join and 3 for the build and the oracle, plus the reads of the 6 GB file for the checksums), plus the download time of 11.4 GB.

LABELS (one Tower claim per label OUT=<label>; the Worker starts `bash ./run_ab.sh`; first `sha256sum -c SHA256SUMS`)
  smoke  the stand-in data root (micro) through generate, check-data --deep and prepare, and the self-test of the download check; no network; about a minute
  build  fetch, join, generate --profile small, check-data --deep, prepare; writes $WORK_ROOT/{data,work} and results/build/{digest.sha256,oracle-summary.json,join-report.json,inputs.json}
Last line of results/$OUT/run.log: FINAL PASS or FINAL FAIL. Exit 0 PASS, 1 a step failed, 2 usage or SHA256SUMS differ, 4 a precondition (disk, uv, harness pin).
A build that stopped half way is resumed by calling `build` again (finished downloads are checked and kept, load/build.json records finished stages of the generator).
The answers: params.json holds the 20 seeded bindings of CM01 to CM04 and CM06 to CM09 and the share of bindings whose citation step finds something; golden.json.gz the exact top-10 of every binding by a float32 scan with a float64 re-score, cross-checked against the published top-100 for CM01, CM03, CM04 and CM07; `answers_sha256` in oracle-summary.json is their digest.
REMOVE WHEN: the small pass of the cross-model lane has run on this data root (#794).
