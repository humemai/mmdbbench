import com.arcadedb.Constants;
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.select.*;
import com.arcadedb.schema.*;
import java.io.File;
import java.util.*;
import java.util.stream.*;

/** Select API page claims, with and without an index. arg0 = base path. */
public class JavaSelect {
  static void del(File f) { if (!f.exists()) return; if (f.isDirectory()) for (File c : f.listFiles()) del(c); f.delete(); }
  public static void main(String[] a) throws Exception {
    System.out.println("version=" + Constants.getRawVersion() + " build=" + Constants.getBuildNumber() + " java=" + System.getProperty("java.version"));
    System.out.println("QueryNotIdempotentException superclass chain: " + chain(com.arcadedb.exception.QueryNotIdempotentException.class) + " isIAE=" + (IllegalArgumentException.class.isAssignableFrom(com.arcadedb.exception.QueryNotIdempotentException.class)));
    for (boolean indexed : new boolean[] { false, true }) {
      del(new File(a[0] + "-" + indexed));
      Database db = new DatabaseFactory(a[0] + "-" + indexed).create();
      DocumentType t = db.getSchema().createDocumentType("P");
      t.createProperty("age", Type.INTEGER); t.createProperty("name", Type.STRING);
      if (indexed) db.getSchema().createTypeIndex(Schema.INDEX_TYPE.LSM_TREE, false, "P", "age");
      db.transaction(() -> {
        db.newDocument("P").set("name", "Alice", "age", 20).save();
        db.newDocument("P").set("name", "Bob", "age", 30).save();
        db.newDocument("P").set("name", "Carol").save();             // age missing
        db.newDocument("P").set("name", "Dave", "age", null).save(); // age null
        db.newDocument("P").set("name", "Eve", "age", 50).save();
      });
      System.out.println("--- indexed=" + indexed);
      System.out.println("lt(30): " + names(db.select().fromType("P").where().property("age").lt().value(30).documents().toList()));
      System.out.println("le(30): " + names(db.select().fromType("P").where().property("age").le().value(30).documents().toList()));
      System.out.println("gt(20): " + names(db.select().fromType("P").where().property("age").gt().value(20).documents().toList()));
      System.out.println("ge(20): " + names(db.select().fromType("P").where().property("age").ge().value(20).documents().toList()));
      System.out.println("between(20,30): " + names(db.select().fromType("P").where().property("age").between().values(20, 30).documents().toList()));
      System.out.println("neq(30): " + names(db.select().fromType("P").where().property("age").neq().value(30).documents().toList()));
      System.out.println("isNull: " + names(db.select().fromType("P").where().property("age").isNull().documents().toList()));
      System.out.println("isNotNull: " + names(db.select().fromType("P").where().property("age").isNotNull().documents().toList()));
      System.out.println("in(20,50): " + names(db.select().fromType("P").where().property("age").in().value(List.of(20, 50)).documents().toList()));
      System.out.println("like(%a%): " + names(db.select().fromType("P").where().property("name").like().value("%a%").documents().toList()));
      System.out.println("ilike(%a%): " + names(db.select().fromType("P").where().property("name").ilike().value("%a%").documents().toList()));
      System.out.println("ilike(a%): " + names(db.select().fromType("P").where().property("name").ilike().value("a%").documents().toList()));
      System.out.println("like(age,'3%') (non-string value): " + names(db.select().fromType("P").where().property("age").like().value("3%").documents().toList()));
      System.out.println("ilike on missing property 'zzz': " + names(db.select().fromType("P").where().property("zzz").ilike().value("a%").documents().toList()));
      System.out.println("AND/OR precedence: " + names(db.select().fromType("P").where().property("age").gt().value(25).and().property("name").eq().value("Bob").or().property("name").eq().value("Alice").documents().toList()));
      SelectIterator<Document> it = db.select().fromType("P").where().property("age").eq().value(30).documents();
      it.nextOrNull();
      Map<String, Object> m = it.getMetrics();
      for (var e : m.entrySet()) System.out.println("metrics " + e.getKey() + " = " + e.getValue() + " (" + e.getValue().getClass().getName() + ")");
      try { long evaluatedRecords = (long) m.get("evaluatedRecords"); int usedIndexes = (int) m.get("usedIndexes"); System.out.println("doc cast ok: " + evaluatedRecords + " " + usedIndexes); } catch (Throwable e) { System.out.println("doc cast -> EXC " + e); }
      System.out.println("count(skip 1, limit 2) over 5 docs: " + db.select().fromType("P").skip(1).limit(2).count() + " (docs: 'Respects skip() and limit()')");
      System.out.println("count(limit 2) over 5 docs: " + db.select().fromType("P").limit(2).count());
      db.close();
    }
    System.exit(0);
  }
  static String chain(Class<?> c) { StringBuilder sb = new StringBuilder(); while (c != null) { sb.append(c.getName()).append(" > "); c = c.getSuperclass(); } return sb.toString(); }
  static List<String> names(List<Document> l) { return l.stream().map(d -> d.getString("name")).sorted().collect(Collectors.toList()); }
}
