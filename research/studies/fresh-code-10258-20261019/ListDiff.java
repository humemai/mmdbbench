// REMOVE WHEN: the 10258 list-grouping-key review is answered.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
/** Fixed battery of list-key / DISTINCT queries on a small graph; prints sorted rows. Diff the output of two jars. */
public class ListDiff {
  public static void main(String[] a) {
    DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); Database db = f.create();
    db.command("sql","CREATE VERTEX TYPE N"); db.command("sql","CREATE EDGE TYPE E");
    Random r = new Random(3); int n = 24; RID[] rid = new RID[n];
    db.begin();
    for (int i=0;i<n;i++){ var v=db.newVertex("N").set("id",(long)i).set("g",(long)(i%4)); int t=i%5; if (t==0) v.set("tags", new ArrayList<>(List.of(1L,2L))); else if (t==1) v.set("tags", new ArrayList<>(List.of(1.0,2.0))); else if (t==2) v.set("tags", new ArrayList<>()); else if (t==3) v.set("tags", new ArrayList<>(List.of("x"))); v.save(); rid[i]=v.getIdentity(); }
    for (int k=0;k<40;k++){ int x=r.nextInt(n), y=r.nextInt(n); if (x%3!=0) rid[x].asVertex().newEdge("E", rid[y]).save(); }
    db.commit();
    String[] qs = {
      "MATCH (n:N) WITH collect(n) AS r1 MATCH (m:N) WITH r1, collect(DISTINCT m) AS r2 MATCH (k:N) WITH r1, r2, k.g AS g, count(*) AS c RETURN size(r1) AS s1, size(r2) AS s2, g, c",
      "MATCH (n:N) WITH collect(n.id) AS r1 UNWIND r1 AS x WITH r1, x % 3 AS p, collect(DISTINCT x) AS xs RETURN size(r1) AS s, p, size(xs) AS c",
      "UNWIND range(1,5) AS i WITH reduce(acc = [], x IN range(1,i) | acc + [x]) AS l RETURN l, count(*) AS c",
      "UNWIND range(1,6) AS i WITH [] AS base, i WITH base + [i % 3] AS l RETURN l, count(*) AS c",
      "UNWIND range(1,6) AS i WITH [1, 2] AS l, i % 2 AS p RETURN l, p, count(*) AS c",
      "WITH [1] AS x UNWIND [x, x, [1.0], x] AS y RETURN y, count(*) AS c",
      "MATCH (n:N) RETURN n.tags AS t, count(*) AS c",
      "MATCH (n:N) RETURN DISTINCT n.tags AS t",
      "MATCH (n:N) WITH n.tags AS t, n.g AS g RETURN t, g, count(*) AS c",
      "MATCH (n:N) WITH DISTINCT n.tags AS t, n.g AS g RETURN t, g",
      "MATCH (n:N) WITH n.tags AS t, collect(n.id) AS ids RETURN t, size(ids) AS c",
      "MATCH (n:N) SET n.tags = coalesce(n.tags, []) + [0] RETURN n.tags AS t, count(*) AS c",
      "MATCH (n:N) WITH n.tags AS t SET t = t RETURN t, count(*) AS c",
      "MATCH (n:N) OPTIONAL MATCH (n)-[:E]->(m) RETURN DISTINCT *",
      "MATCH (n:N) OPTIONAL MATCH (n)-[:E]->(m) WITH DISTINCT * RETURN count(*) AS c",
      "MATCH (n:N) OPTIONAL MATCH (n)-[:E]->(m) WITH DISTINCT m, n.g AS g RETURN m, g",
      "MATCH (n:N) OPTIONAL MATCH (n)-[:E]->(m) WITH DISTINCT m.tags AS t, n.tags AS u RETURN t, u",
      "MATCH (n:N) OPTIONAL MATCH (n)-[:E]->(m) RETURN DISTINCT n.tags AS t, m.tags AS u",
      "MATCH (n:N)-[:E]->(m:N) WITH n, collect(DISTINCT m.g) AS gs WITH gs, count(*) AS c RETURN gs, c",
      "MATCH (n:N)-[:E]->(m:N) WITH n, collect(m.tags) AS gs WITH gs, count(*) AS c RETURN gs, c",
      "MATCH (n:N)-[:E]->(m:N) WITH n, collect(DISTINCT m) AS ms WITH ms, n.g AS g, count(*) AS c RETURN size(ms) AS s, g, c",
      "MATCH (n:N) WITH collect(n) AS all UNWIND all AS x WITH all, x.g AS g, count(*) AS c RETURN size(all) AS s, g, c",
      "MATCH (n:N) WITH collect(n) AS all MATCH (m:N) WITH all, m WHERE m.g = 1 WITH all, collect(m.id) AS ids RETURN size(all) AS s, ids",
      "MATCH (n:N) WITH collect(n.tags) AS ts UNWIND ts AS t RETURN t, count(*) AS c",
      "MATCH (n:N) WITH n.g AS g, collect(n.tags) AS ts WITH ts, count(*) AS c RETURN ts, c",
      "UNWIND [[1,2],[1,2],[2,1]] AS l WITH l, count(*) AS c RETURN l, c",
      "UNWIND [{a:1},{a:1.0},{a:2}] AS m RETURN m, count(*) AS c",
      "UNWIND [1,1.0,toFloat(1),toInteger(1)] AS x RETURN x, count(*) AS c",
      "UNWIND [date('2020-01-01'), date('2020-01-01'), datetime('2020-01-01T00:00:00Z'), localdatetime('2020-01-01T00:00:00')] AS x RETURN DISTINCT x",
      "UNWIND [duration('P1D'), duration('PT24H'), duration('P1D')] AS x RETURN x, count(*) AS c",
      "UNWIND [point({x:1,y:2}), point({x:1,y:2}), point({x:1.0,y:2.0})] AS x RETURN x, count(*) AS c",
    };
    for (String q : qs) {
      List<String> out = new ArrayList<>();
      try (ResultSet rs = db.query("opencypher", q)) { while (rs.hasNext()) { Result x = rs.next(); out.add(new TreeMap<>(x.toMap()).toString().replaceAll("#\\d+:\\d+", "#rid")); } }
      catch (Throwable t) { out.add("ERR " + t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).split("\n")[0]); }
      Collections.sort(out);
      System.out.println("Q " + q + "\n" + String.join("\n", out));
    }
    db.drop();
  }
}
