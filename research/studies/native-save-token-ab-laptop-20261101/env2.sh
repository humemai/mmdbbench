# sourced by run_ab2.sh / run_one2.sh / prep2.sh / dry2.sh / release2.sh / build-dbs2.sh. REMOVE WHEN: the native-save-token-ab-laptop study (README in this folder, sections "Second run, OUT=ab2" and "Third run, OUT=ab3") is finished and its verdict is posted on ArcadeData/arcadedb-python PR 194 and folded into DECISIONS.
# Third run (OUT=ab3), RE-PINNED 2026-11-03 (the scripts keep their "2" names: they serve the second and the third run, the run is chosen by RUN below):
# arms A and Z = the native wheel CI built at main 317ae30 (artifact native-wheel-linux-x86_64 of run 41492149237, ArcadeData/arcadedb-python; 317ae30 IS current origin/main, so the wheel was built from exactly main's src/ and native/);
# B = A's installed tree with ONLY src/arcadedb/_native/records.py and src/arcadedb/_native/database.py replaced by the files of PR 194 at head 200309dcaf7cd102ecf6d1e4374eb5ae8dee1781 (lazy fingerprint encoded straight to bytes, commit 5cd0a91; save() needs a transaction, database.py tracks _auto_transaction; its database.py is byte-identical to head 3492acb's). libarcadedb.so is byte-identical in A and B.
# Engine of this wheel: 26.10.2, as the second run's wheel (main 87ecaf0). The databases were built by build-dbs2.sh with the 52dec6f wheel for OUT=ab2 and are SHARED, read-only, by the third run (same engine release, manifest unchanged; $DBS points into the ab2 base). The second run (OUT=ab2) used: wheel run 41459098930 (main 87ecaf0) sha256 5ecdcff48cef30dfb5b5fcadccdc238d8e80fa3d206ebca92965ddfcfb875f1a, PR head 3492acbf37fd291396bd96dd2abf54bf2c1fcc72 (records.py sha256 26842fb2ea58dcec7273ab57910f60d5a96b311577d897ed5a85ee765924a9bc), libarcadedb.so sha256 e959346a4a8275ba56bddca0f4c1291d2a227dd95367baeeb450d9aa4c815ef9; its trees stay in ~/build-scratch/native-save-token-ab2/x.
# Re-pinned 2026-11-03 (third run ab3, before its release): main gained #202 and #201 (_native/records.py, database.py), which made the 317ae30 pin STALE; PR 194 merged main (4023a03, records.py conflict resolved with #202's :rid parameters). Old values: wheel run 41492149237 (8f749c1a...), PR head 200309d.
# Re-pinned again 2026-11-03 16:24 KST: #207 (8031fe7, native notices + build-image.sh report flag) touched native/, which the repo pin covers; src/ is unchanged since e1f5499 (records.py and database.py hash equal), so arm B's overlay (PR 194 4023a03) is unchanged; only the wheel and libarcadedb.so moved. Old: wheel nightly run 41573661644 (1ef05a24...), so e216b7a0....
# Fourth run (OUT=ab4), RE-PINNED 2026-11-04 03:38 KST: PR 194 head ea2b429 (copy of the values as read compared by value instead of three fingerprints; the read-back skipped for kinds stored exactly as sent; issuecomment-6611893953). Arm A unchanged (main 8031fe7 wheel; main since moved only in src/arcadedb/async_executor.py, outside the pin). database.py of ea2b429 equals 4023a03's (same sha256). Backups: env2.sh.pre-ea2b429, pinned2.env.pre-ea2b429.
RUN=ab4                           # the run: default OUT of run_ab2.sh, the skip marker id, the dry-run folder
LABEL_A="main 8031fe7"; LABEL_B="PR 194 ea2b429"   # arms.txt labels (score.py reads them)
DESC_A="CI native wheel of main 8031fe7 (push run 41594705676, artifact native-wheel-linux-x86_64; main's src/ and native/ exactly)"
DESC_B="arm A tree with only _native/records.py and _native/database.py of PR 194 head ea2b429e52de447b52f40a1caa39d2bd62964262"
SKIP_ID=native-save-token-ab-laptop-20261101@$RUN
DRYN=dry4                         # dry run output: $H/$DRYN, logs prep-$DRYN.log (prep-dry4.log), $DRYN.log, $DRYN-info.txt
BASE=$HOME/build-scratch/native-save-token-ab3
WHEEL_A=$BASE/dl-8031fe7/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
SHA_WHEEL_A=12d119b8e2ddfebb8cc699d15c5124e8f3aa6c4f08061a8e9f1ce1681134a79f
RECORDS_A=68b90cac9fa5e2b3ca7da10044cea92d8aa6056a92a5888d6fc0dedc32070ed5   # sha256 of src/arcadedb/_native/records.py in the wheel = main (8031fe7; same file as e1f5499)
DATABASE_A=17def316f2144c1254dffba4ca4cee42f2284254e149685dfda7acee5a0178b3  # sha256 of src/arcadedb/_native/database.py in the wheel = main
RECORDS_B_FILE=$BASE/src/records.pr194-ea2b429.py   # git show ea2b429e52de447b52f40a1caa39d2bd62964262:src/arcadedb/_native/records.py
RECORDS_B=ce860491302bcb4a23180cc3993502a14a8892251e14dc097ddeadcff6cb733d
DATABASE_B_FILE=$BASE/src/database.pr194-ea2b429.py   # the same for src/arcadedb/_native/database.py
DATABASE_B=0b3586e428f2ecc7e41ec0283b5c6a53e756a82c9e72d243d09c9db37fa867d8
SO_SHA=e30a7f6e3286f758bb7871169418e6cd36a9dda681acd5ee171c196dd44f948a   # libarcadedb.so, the same file in A and B
# TREE_SHA_A, TREE_SHA_B (find . -type f (no .pyc) | sort | sha256sum | sha256sum) are pinned by `PIN=1 TREES_ONLY=1 bash prep2.sh` into pinned2.env (once)
[ -s "$(dirname "${BASH_SOURCE[0]}")/pinned2.env" ] && . "$(dirname "${BASH_SOURCE[0]}")/pinned2.env"
TREE_A=$BASE/x/armA
TREE_B=$BASE/x/armB
DBS=$HOME/build-scratch/native-save-token-ab2/db   # docs_small/ docs_medium/ graph/ (build_dbs.py, cores 8-15; built for OUT=ab2, shared with OUT=ab3), copied to the arm's work directory for every run
PYV=3.12
NP_=2.5.4
ISOLATE_ARGS="-Xmx$(awk '/MemTotal/{print int($2*0.8/1024)}' /proc/meminfo)m"   # as in env.sh
PROG=$H/read_cost2.py
WORK=$BASE/work
