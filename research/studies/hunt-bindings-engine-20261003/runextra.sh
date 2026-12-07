#!/usr/bin/env bash
# runextra.sh: the extra runs the drafts cite (they were first run by a script that also ran the combined-fix build, since deleted):
# the JVM-flag form of the time-zone repro on main, and the lazy-scan row after close with its stack on main and the two older builds.
cd "$(dirname "$0")"
for J in 25 21; do
  JOPTS=-Duser.timezone=Asia/Seoul ERRFILE=out/DateToJsonTimeZone-cecb-jdk$J-flag-seoul.err ./run.sh repro/DateToJsonTimeZone.java cecb $J jvm > out/DateToJsonTimeZone-cecb-jdk$J-flag-seoul.txt
  JOPTS=-Duser.timezone=America/Los_Angeles ERRFILE=out/DateToJsonTimeZone-cecb-jdk$J-flag-la.err ./run.sh repro/DateToJsonTimeZone.java cecb $J jvm > out/DateToJsonTimeZone-cecb-jdk$J-flag-la.txt
done
for L in cecb oct 2691; do ./run.sh probe/LazyAfterClose.java $L 25 > out/probe-LazyAfterClose-$L-jdk25.txt; done
