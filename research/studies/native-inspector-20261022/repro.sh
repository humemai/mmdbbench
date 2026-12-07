#!/usr/bin/env bash
# usage: repro.sh PORT   (server started with root password playwithdata123)
P=$1; A="root:playwithdata123"; B=http://localhost:$P/api/v1
post() { # path, json
  curl -s -u $A -H 'Content-Type: application/json' -X POST "$B/$1" -d "$2" -w '  [HTTP %{http_code}]\n'; }
echo "== setup (via command endpoint)"
curl -s -u $A -X POST "$B/server" -d '{"command":"create database insp"}' -w '  [HTTP %{http_code}]\n'
post command/insp '{"language":"sql","command":"CREATE VERTEX TYPE T"}'
post command/insp '{"language":"sql","command":"INSERT INTO T SET a = 1"}'
Q() { echo; echo "== POST /query: $1"; python3 -I -c 'import json,sys;print(json.dumps({"language":"sql","command":sys.argv[1]}))' "$1" > /tmp/insp_body.json
  curl -s -u $A -H 'Content-Type: application/json' -X POST "$B/query/insp" -d @/tmp/insp_body.json -w '  [HTTP %{http_code}]\n'; }
Q 'SELECT FROM T'
Q 'INSERT INTO T SET a = 2'
Q 'CREATE VERTEX TYPE Top'
Q 'SELECT FROM (CREATE VERTEX TYPE FromDdl)'
Q 'SELECT (INSERT INTO T SET a = 3) AS r FROM T LIMIT 1'
Q 'SELECT FROM T LET $y = (INSERT INTO T SET a = 4)'
Q 'SELECT FROM T LET $y = (DELETE FROM T WHERE a = 1)'
echo; echo "== state after (via command endpoint, a write-capable path used only for reading)"
post command/insp '{"language":"sql","command":"SELECT a FROM T ORDER BY a"}'
post command/insp '{"language":"sql","command":"SELECT name FROM schema:types ORDER BY name"}'
