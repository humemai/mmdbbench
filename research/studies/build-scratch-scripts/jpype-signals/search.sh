#!/bin/bash
# collects candidate issue/PR numbers for many terms; gh search (read only)
out=$BUILD_SCRATCH/jpype-signals/search-raw.tsv
: > $out
terms=( "signal" "interrupt" "Ctrl-C" "Ctrl+C" "KeyboardInterrupt" "SIGTERM" "SIGINT" "SIGSEGV" "segfault" "segmentation fault" "crash" "PyErr_SetInterrupt" "JPypeSignal" "interrupt=" "startJVM interrupt" "GIL" "shutdown" "deadlock" "SIGABRT" "SIGHUP" "sun.misc.Signal" "InterruptedException" "hs_err" "handler thread" "daemon thread" "atexit" "exit" "kill" "terminate" "PyGILState" "JPPyCallAcquire" "thread state" "shutdownJVM" "Ctrl" "sigaction" "signal handler" "jni" "-Xrs" "interactive" "ipython" "jupyter" "Windows signal" )
for t in "${terms[@]}"; do
  for kind in issues prs; do
    gh search $kind --repo jpype-project/jpype "$t" --limit 200 --json number,title,state,updatedAt 2>/dev/null \
      | jq -r --arg k "$kind" --arg t "$t" '.[] | [$k,.number,.state,.updatedAt[0:10],$t,.title]|@tsv' >> $out
  done
done
wc -l $out
