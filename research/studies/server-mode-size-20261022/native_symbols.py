#!/usr/bin/env python3
"""native_symbols.py LIB OUT.json: distinct class-name strings in the image (every type that survived closed-world analysis has its name string in the
image heap), counted per package prefix, plus a few exact class names. Uses `strings -a`."""
import json, re, subprocess, sys
names = set(subprocess.run(["strings", "-a", "-n", "10", sys.argv[1]], capture_output=True, text=True).stdout.split("\n"))
pre = ["com.arcadedb.server.", "com.arcadedb.server.http.", "com.arcadedb.postgres.", "com.arcadedb.redis.", "com.arcadedb.bolt.", "com.arcadedb.graphql.", "com.arcadedb.mcp.",
       "com.arcadedb.network.", "com.arcadedb.remote.", "com.arcadedb.integration.", "com.arcadedb.query.sql.", "com.arcadedb.query.opencypher.", "io.undertow.", "org.xnio.",
       "org.jboss.", "org.wildfly.", "io.swagger.", "io.micrometer.", "org.slf4j.", "org.apache.lucene.", "com.arcadedb.engine."]
exact = ["com.arcadedb.server.ArcadeDBServer", "com.arcadedb.server.http.HttpServer", "com.arcadedb.postgres.PostgresProtocolPlugin", "com.arcadedb.redis.RedisProtocolPlugin",
         "com.arcadedb.bolt.BoltProtocolPlugin", "com.arcadedb.mcp.MCPPlugin", "com.arcadedb.server.backup.AutoBackupSchedulerPlugin", "io.undertow.Undertow",
         "org.xnio.nio.NioXnio", "com.arcadedb.graphql.query.GraphQLQueryEngineFactory", "com.arcadedb.redis.query.RedisQueryEngineFactory"]
rx = re.compile(r"^[A-Za-z_][\w.$]*$")
out = {"prefix_counts": {p: sum(1 for n in names if n.startswith(p) and rx.match(n)) for p in pre}, "exact_present": {e: e in names for e in exact},
       "studio_static_hits": sum(1 for n in names if "studio" in n.lower() and ("index.html" in n or ".js" in n))}
json.dump(out, open(sys.argv[2], "w"), indent=1); print(json.dumps(out))
