import com.arcadedb.gremlin.ArcadeGraph;
import org.apache.tinkerpop.gremlin.structure.*;
import java.math.BigDecimal;
public class Diff2 {
  static void build(ArcadeGraph g) {
    Vertex[] p = new Vertex[7];
    Object[][] props = {
        {"n", 1, "name", "marko", "age", 29, "score", 1.5, "val", 1},
        {"n", 2, "name", "vadas", "age", 27, "score", 2.5, "val", 1L},
        {"n", 3, "name", "josh", "age", 32, "val", 1.0d},
        {"n", 4, "name", "peter", "age", 35, "score", 0.5, "val", "1"},
        {"n", 5, "name", "lonely", "val", new BigDecimal("1")},
        {"n", 6, "name", "Marko", "age", 29L, "score", 2.5f, "val", true},
    };
    for (int i = 0; i < 6; i++) {
      Object[] kv = new Object[props[i].length + 2];
      kv[0] = T.label; kv[1] = "person";
      System.arraycopy(props[i], 0, kv, 2, props[i].length);
      p[i + 1] = g.addVertex(kv);
    }
    Vertex s1 = g.addVertex(T.label, "software", "n", 10, "name", "lop", "lang", "java");
    Vertex s2 = g.addVertex(T.label, "software", "n", 11, "name", "ripple", "lang", "java");
    Vertex s3 = g.addVertex(T.label, "software", "n", 12, "name", "tink", "lang", "go");
    p[1].addEdge("knows", p[2], "w", 0.5, "e", 1);
    p[1].addEdge("knows", p[3], "w", 1.0, "e", 2);
    p[1].addEdge("knows", p[3], "w", 2.0, "e", 3);
    p[2].addEdge("knows", p[2], "w", 3.0, "e", 4);
    p[4].addEdge("knows", p[1], "w", 4.0, "e", 5);
    p[1].addEdge("created", s1, "w", 0.4, "e", 6);
    p[3].addEdge("created", s1, "w", 0.4, "e", 7);
    p[3].addEdge("created", s2, "w", 1.0, "e", 8);
    p[4].addEdge("created", s2, "w", 0.2, "e", 9);
    p[3].addEdge("knows", p[4], "e", 10);
    p[6].addEdge("created", s3, "w", 1.0, "e", 11);
    g.tx().commit();
  }
}
