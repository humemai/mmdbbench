#!/usr/bin/env bash
# compile all wrapped java doc blocks in one javac run (parse errors only matter); prints javac output
LD=~/build-scratch/hunt-schema/lib-b22b
docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 8-11 -m 8g -e HOME=/w -v ~/build-scratch/hunt-docs/javablocks:/w/src -v $LD:/alib:ro -w /w --name huntdocs-javablocks eclipse-temurin:25-jdk bash -c 'mkdir -p /w/cls; for f in /w/src/*.java; do javac -nowarn -proc:none -Xmaxerrs 20 -cp "/alib/*" -d /w/cls $f 2>&1 | head -40; done'
