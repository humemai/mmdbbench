#!/usr/bin/env bash
# in docker (amazoncorretto:25 + binutils): mkjre.sh NAME MODULES [strip]
set -e
NAME=$1; MODS=$2; STRIP=${3:-}
rm -rf /out/$NAME
jlink --module-path $JAVA_HOME/jmods --add-modules "$MODS" --ignore-signing-information --strip-debug --no-man-pages --no-header-files --compress zip-9 --output /out/$NAME
if [ "$STRIP" = strip ]; then find /out/$NAME -name '*.so' -exec strip --strip-unneeded {} +; fi
du -sm /out/$NAME; ls -l /out/$NAME/lib/server/libjvm.so /out/$NAME/lib/modules | awk '{print $5,$9}'
