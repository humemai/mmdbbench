#!/usr/bin/env bash
# ghsearch.sh: duplicate searches for the nine findings (issues and PRs, open and closed) on ArcadeData/arcadedb; writes out/gh-search-N.txt
cd "$(dirname "$0")"
s() { # N phrase...
  local n=$1; shift
  for p in "$@"; do
    echo "### issues: $p" >> out/gh-search-$n.txt
    gh search issues --repo ArcadeData/arcadedb "$p" --limit 12 --json number,title,state,updatedAt --jq '.[] | "#\(.number) \(.state) \(.updatedAt[:10]) \(.title[:140])"' >> out/gh-search-$n.txt 2>&1
    sleep 2.5
    echo "### prs: $p" >> out/gh-search-$n.txt
    gh search prs --repo ArcadeData/arcadedb "$p" --limit 8 --json number,title,state,updatedAt --jq '.[] | "#\(.number) \(.state) \(.updatedAt[:10]) \(.title[:140])"' >> out/gh-search-$n.txt 2>&1
    sleep 2.5
  done
}
rm -f out/gh-search-*.txt
s 3 "DATETIME_MICROS" "datetime before 1970" "negative epoch microseconds" "pre-epoch datetime one second" "DateUtils.dateTime" "TimeUnit toSeconds floorMod"
s 9 "database closed record empty properties" "DatabaseIsClosedException" "Possible corrupted record" "read record after database close" "BinarySerializer swallows exception"
s 13 "GraphBatch createVertex" "outChunkRIDCache" "GraphBatch RecordNotFoundException" "GraphBatch rollback duplicated key" "GraphBatch stale cache"
s 14 "createVertices transaction left open" "GraphBatch createVertices rollback" "createVerticesWithRetry" "GraphBatch transaction active after failure"
s 16 "byte[] STRING property" "[B@ stored string" "byte array toString property" "Type.convert String byte[]" "binary value converted to string"
s 19 "createProperty unknown type" "createProperty NullPointerException" "getTypeByName null property" "schema NullPointerException property type" "createProperty invalid type name"
s 20 "NaN JSONArray" "NaN Infinity JSON null" "non finite number JSON" "JSONArray put NaN zero" "Infinity JSON list"
s 22 "byte[] JSON list" "[B@ JSON" "primitive array JSON list" "objectToElement array" "JSONArray byte array toString"
s 8 "LocalDate JSON time zone" "DATE epoch milliseconds timezone" "ZoneId.systemDefault JSON" "Result toJSON DATE" "toJSON date JVM time zone" "JSONObject LocalDate"
echo done
