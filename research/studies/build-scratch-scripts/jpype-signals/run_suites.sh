#!/bin/bash
# usage: run_suites.sh <build> <tree> <jdk>
set -u
b=$1; tree=$2; jdk=$3
S=$BUILD_SCRATCH/jpype-signals
export JAVA_HOME=~/wt-sigint-env/jdks/temurin$jdk
ulimit -c 0
py=$S/venv-$b/bin/python
R=$S/results
cd $tree/test
f=$R/suite-$b-jdk$jdk.txt
{
echo "# $b jdk$jdk tree=$tree commit=$(git -C $tree rev-parse HEAD) $(date -Is)"
echo "## requested files (CI flags: --checkjni)"
taskset -c 8-9 $py -m pytest jpypetest/test_signals.py jpypetest/test_exc.py jpypetest/test_jexception_isinstance.py jpypetest/test_shutdown.py jpypetest/test_thread.py --checkjni -p no:randomly -q --no-header -rf 2>&1 | tail -12
echo "## full suite (CI command: pytest jpypetest --checkjni -n2 --dist loadfile)"
taskset -c 8-9 $py -m pytest jpypetest --checkjni -n2 --dist loadfile -p no:randomly -q --no-header --timeout 600 --junit-xml=$R/suite-$b-jdk$jdk.xml 2>&1 | tail -6
} > $f 2>&1
if [ $b != master ]; then
echo "## SignalInterruptRaceTest x10" >> $f
for i in 1 2 3 4 5 6 7 8 9 10; do taskset -c 8-9 $py -m pytest jpypetest/test_signals.py -k SignalInterruptRaceTest -p no:randomly -q --no-header 2>&1 | tail -1 >> $f; done
fi
rm -f $tree/test/hs_err_pid*.log
echo SUITES-DONE $b $jdk $(date -Is)
