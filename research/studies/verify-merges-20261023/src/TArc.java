import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import com.google.gson.*;
import java.io.*;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;

/** REMOVE WHEN: the temporal candidates are filed or dropped.
 *  args: DBDIR QUERIES.jsonl OUT.jsonl. Fresh database; each query {"id","q","write"?} runs through the openCypher engine
 *  (write=true: inside begin/commit). Every cell is encoded as [type, text]: null, bool, int, float, dec, str, list, other:<java class>. */
public class TArc {
  static JsonElement enc(Object v) {
    JsonArray a = new JsonArray();
    if (v == null) { a.add("null"); a.add(""); }
    else if (v instanceof Boolean) { a.add("bool"); a.add(v.toString()); }
    else if (v instanceof Long || v instanceof Integer || v instanceof Short || v instanceof Byte) { a.add("int"); a.add(v.toString()); }
    else if (v instanceof Double || v instanceof Float) { a.add("float"); a.add(Double.toString(((Number) v).doubleValue())); }
    else if (v instanceof BigDecimal) { a.add("dec"); a.add(v.toString()); }
    else if (v instanceof String) { a.add("str"); a.add((String) v); }
    else if (v instanceof Collection) { a.add("list"); JsonArray l = new JsonArray(); for (Object x : (Collection<?>) v) l.add(enc(x)); a.add(l); }
    else { a.add("other:" + v.getClass().getName()); a.add(String.valueOf(v)); }
    return a;
  }
  public static void main(String[] a) throws Exception {
    System.setProperty("java.util.logging.level", "WARNING");
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    System.out.println("#META engine=" + com.arcadedb.Constants.getVersion() + " java=" + System.getProperty("java.version") + " tz=" + TimeZone.getDefault().getID());
    ExecutorService ex = Executors.newCachedThreadPool(r -> { Thread t = new Thread(r); t.setDaemon(true); return t; });
    int n = 0;
    try (BufferedReader rd = Files.newBufferedReader(Paths.get(a[1]), StandardCharsets.UTF_8);
         PrintWriter pw = new PrintWriter(Files.newBufferedWriter(Paths.get(a[2]), StandardCharsets.UTF_8))) {
      String line;
      while ((line = rd.readLine()) != null) {
        if (line.isBlank()) continue;
        JsonObject q = JsonParser.parseString(line).getAsJsonObject();
        final String id = q.get("id").getAsString(), query = q.get("q").getAsString();
        final boolean write = q.has("write") && q.get("write").getAsBoolean();
        Future<JsonArray> fu = ex.submit(() -> {
          JsonArray rows = new JsonArray();
          if (write) {
            db.begin();
            try (ResultSet rs = db.command("opencypher", query)) {
              while (rs.hasNext()) {
                Result r = rs.next(); JsonObject o = new JsonObject();
                for (String pn : r.getPropertyNames()) o.add(pn, enc(r.getProperty(pn)));
                rows.add(o);
              }
            }
            db.commit();
          } else {
            try (ResultSet rs = db.query("opencypher", query, new HashMap<>())) {
              while (rs.hasNext()) {
                Result r = rs.next(); JsonObject o = new JsonObject();
                for (String pn : r.getPropertyNames()) o.add(pn, enc(r.getProperty(pn)));
                rows.add(o);
                if (rows.size() > 5000) break;
              }
            }
          }
          return rows;
        });
        JsonObject out = new JsonObject(); out.addProperty("id", id);
        try {
          out.add("rows", fu.get(30, TimeUnit.SECONDS)); out.addProperty("ok", true);
        } catch (TimeoutException te) {
          fu.cancel(true); out.addProperty("ok", false); out.addProperty("err", "TIMEOUT");
        } catch (ExecutionException ee) {
          Throwable c = ee.getCause() == null ? ee : ee.getCause();
          out.addProperty("ok", false); out.addProperty("err", c.getClass().getSimpleName() + ": " + String.valueOf(c.getMessage()).replace("\n", " "));
          if (write) try { ex.submit(() -> { if (db.isTransactionActive()) db.rollback(); return null; }).get(); } catch (Exception ignore) { }
        }
        pw.println(out.toString());
        if (++n % 500 == 0) { pw.flush(); System.out.println("done " + n); }
      }
    }
    db.close();
    System.exit(0);
  }
}
