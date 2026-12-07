import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

// cypher-expressions.adoc, "SQL Function Bridge": "a bridge to all ArcadeDB SQL functions". Which SQL functions does openCypher not know?
public class CypherBridgeCoverage {
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    String[] names = { "pow", "sqrt", "abs", "format", "coalesce", "ifnull", "eval", "uuid", "sysdate", "date", "median", "stddev", "variance", "percentile", "mode", "list", "set", "map", "first", "last", "distinct", "unionall", "intersect", "difference", "symmetricDifference", "strcmpci", "if", "bool_and", "bool_or", "circle", "rectangle", "point", "lineString", "polygon", "distance", "randomInt", "encode", "decode", "normalize", "vectorAdd", "vectorNormalize", "vectorCosineSimilarity" };
    List<String> unknown = new ArrayList<>(), known = new ArrayList<>();
    for (String n : names) {
      try (ResultSet rs = db.query("opencypher", "RETURN " + n + "() AS r")) { while (rs.hasNext()) rs.next(); known.add(n); }
      catch (Throwable t) {
        String m = String.valueOf(t.getMessage());
        if (m.contains("UnknownFunction") || m.contains("Unknown function")) unknown.add(n); else known.add(n);
      }
    }
    System.out.println("openCypher does not know (" + unknown.size() + "): " + unknown);
    System.out.println("openCypher knows (" + known.size() + "): " + known);
    db.close();
  }
}
