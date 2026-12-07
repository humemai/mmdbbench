#!/usr/bin/env bash
# Read-only duplicate search of ArcadeData/arcadedb (issues and PRs, open and closed; REST search/issues).
# Usage: upstream/dupsearch.sh > upstream/dup-search-YYYYMMDD.txt
# 2026-11-12 (second run, before the final text): added compressionLevel, compressionThreads, JSONL export slow, EXPORT DATABASE gzip
# and a "recently updated export items" pass.
export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh
cd /tmp || exit 1
echo "# run $(date -Iseconds) by upstream/dupsearch.sh (read-only gh search of ArcadeData/arcadedb issues and PRs, open and closed; REST search/issues)"
echo "# main at that time: $(gh api repos/ArcadeData/arcadedb/commits/main --jq '.sha + " " + .commit.committer.date')"
for q in "export compression" "export gzip" "export tgz" "Deflater" "export slow" "export vector" "BEST_SPEED" "compression level" "parallel export" "export uncompressed" "JsonlExporterFormat" "GZIPOutputStream" "EXPORT DATABASE performance" "export database speed" "export multithread" "jsonl.tgz" "compressionLevel" "compressionThreads" "JSONL export slow" "EXPORT DATABASE gzip"; do
  echo "=== $q"
  gh api -X GET search/issues -f q="repo:ArcadeData/arcadedb $q" -f per_page=15 -f sort=updated --jq '"total=\(.total_count)", (.items[] | "\(.number)\t\(.state)\t\(if .pull_request then "PR" else "issue" end)\t\(.updated_at[0:10])\t\(.title[0:130])")' 2>&1
  sleep 3
done
echo "=== export, updated since 2026-11-11 (anything new that touches export)"
gh api -X GET search/issues -f q="repo:ArcadeData/arcadedb export updated:>=2026-11-11" -f per_page=30 -f sort=updated --jq '"total=\(.total_count)", (.items[] | "\(.number)\t\(.state)\t\(if .pull_request then "PR" else "issue" end)\t\(.updated_at[0:10])\t\(.title[0:130])")' 2>&1
