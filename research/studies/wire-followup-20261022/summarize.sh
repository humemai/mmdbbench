#!/usr/bin/env bash
# REMOVE WHEN: the wire-followup drafts are filed or dropped. summarize.sh: the lines of out/ that decide the pending questions (run after out/ALL.done exists, or any time for what is there).
cd "$(dirname "$0")/out"
for f in wire-main564-small.txt wire-pypi26102-small.txt; do echo "######## $f (held connections across close/open/restore; mongodb is #10562)"; [ -f $f ] && grep -E "^==|^restore|postgres-held|bolt-held|redis-held|grpc-held|WRONG" $f | cut -c1-210; done
for f in wire-main564-drop.txt wire-main564-drop-prod.txt wire-pypi26102-drop.txt wire-pypi26102-drop-prod.txt; do echo "######## $f (drop + create same name; B = dropped: look at the path in the replies, the gRPC status; C/D = recreated)"; [ -f $f ] && grep -E "^== (B|C|D)|bolt  |mongodb  |redis-new|redis-held|grpc-new|postgres  " $f | cut -c1-300; done
for f in batch-main564.txt batch-pypi26102.txt; do echo "######## $f"; [ -f $f ] && grep -E "^DIFF|SUMMARY|^==" $f | cut -c1-300; done
