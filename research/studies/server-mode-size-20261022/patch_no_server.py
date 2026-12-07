#!/usr/bin/env python3
"""Make the no-server native variant: usage patch_no_server.py WORKTREE. Removes every use of ArcadeDBServer from the native glue
(arcadedb_server_start/stop in ArcadeLib, arcadedb_n_server_start/stop/db in ArcadeNative), the wildfly Substitutions shadow class,
and the server-side modules from the pom (server, network, console [pulls server], studio, postgresw, redisw, bolt, graphql, mcp)."""
import re, sys, pathlib
wt = pathlib.Path(sys.argv[1]) / "native-spike"
(wt / "src/main/java/org/wildfly/common/Substitutions.java").unlink()
lib = wt / "src/main/java/org/humemai/nativelib"

def cut(text, entry, last_entry=None):
    """drop from the Javadoc above the @CEntryPoint(name=entry) to the closing brace of the method of last_entry (default entry)"""
    i = text.index(f'@CEntryPoint(name = "{entry}")')
    start = text.rfind("\n  /**", 0, i)
    j = text.index(f'@CEntryPoint(name = "{last_entry or entry}")')
    end = text.index("\n  }\n", j) + len("\n  }\n")
    return text[:start] + "\n" + text[end:]

p = lib / "ArcadeLib.java"; t = p.read_text()
t = cut(t, "arcadedb_server_start", "arcadedb_server_stop")
t = re.sub(r"import com\.arcadedb\.server\.ArcadeDBServer;\n", "", t)
t = re.sub(r".*private static volatile ArcadeDBServer server;\n", "", t)
p.write_text(t)

p = lib / "ArcadeNative.java"; t = p.read_text()
t = cut(t, "arcadedb_n_server_start", "arcadedb_n_server_db")
t = re.sub(r"import com\.arcadedb\.server\.ArcadeDBServer;\n", "", t)
t = re.sub(r".*private static final Map<Long, ArcadeDBServer> SERVERS = .*\n", "", t)
p.write_text(t)

drop = {"arcadedb-server", "arcadedb-network", "arcadedb-console", "arcadedb-studio", "arcadedb-postgresw", "arcadedb-redisw",
        "arcadedb-bolt", "arcadedb-graphql", "arcadedb-mcp"}
p = wt / "pom.xml"; t = p.read_text()
head, sep, tail = t.partition("</dependencyManagement>")
def keep(m):
    a = re.search(r"<artifactId>([^<]+)</artifactId>", m.group(0)).group(1)
    return "" if a in drop else m.group(0)
tail = re.sub(r"[ \t]*<dependency>.*?</dependency>\n", keep, tail, flags=re.S)
p.write_text(head + sep + tail)
