cd /jars
ls *.jar | grep -v -E "jboss|wildfly|smallrye|spatial-extras" > /tmp/list
xargs -a /tmp/list jdeps --multi-release 25 --ignore-missing-deps -s 2>/dev/null | grep -E "java\.|jdk\." | grep -v "not found" | sed 's/  */ /g' | awk '{print $1, $3}' | grep -E " (java\.desktop|java\.naming|java\.net\.http|java\.prefs|java\.sql|jdk\.jfr|java\.security\.jgss|java\.security\.sasl|java\.transaction\.xa|java\.datatransfer|java\.compiler|jdk\.net|jdk\.unsupported|java\.management|java\.xml)$"
echo ====
xargs -a /tmp/list jdeps --multi-release 25 --ignore-missing-deps --print-module-deps
