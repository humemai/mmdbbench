// REMOVE WHEN: the upstream issues drafted from this folder (issue-*.md) are fixed or declined; then delete the folder.
// java TextNonBmpMin.java DIR BUILD: the queries of issue-opencypher-text-functions.md and issue-sql-split-replace.md. P = U+1F600, Q = U+1F601, X = U+1F200 (shares P's low
// surrogate), D = U+10428 (Deseret small letter), E = U+20000 (CJK Ext B), K = U+4E00. Strings print as \\u{hex code point}, a lone surrogate as \\uXXXX.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
public class TextNonBmpMin {
  static String u(int... cps) { return new String(cps, 0, cps.length); }
  static String esc(Object o) {
    if (o == null) return "null";
    if (o instanceof List<?> l) { List<String> r = new ArrayList<>(); for (Object e : l) r.add(esc(e)); return r.toString(); }
    if (!(o instanceof String s)) return String.valueOf(o);
    StringBuilder b = new StringBuilder("\"");
    for (int i = 0; i < s.length(); ) {
      int c = s.codePointAt(i); i += Character.charCount(c);
      if (c >= 0xD800 && c <= 0xDFFF) b.append(String.format("\\u%04X", c));
      else if (c < 128) b.append((char) c);
      else b.append(String.format("\\u{%X}", c));
    }
    return b.append('"').toString();
  }
  public static void main(String[] a) {
    int P = 0x1F600, Q = 0x1F601, X = 0x1F200, D = 0x10428, E = 0x20000, K = 0x4E00;
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE T");
    db.transaction(() -> db.newVertex("T").set("s", u('a', P, 'b')).save());
    // {language, query, then name=value parameter pairs}; a value starting with "cp:" is a string of those code points (hex, comma separated)
    String[][] qs = {
      {"opencypher", "RETURN ltrim($s, $c) AS v", "s=cp:1F601,1F600", "c=cp:1F600"},
      {"opencypher", "RETURN rtrim($s, $c) AS v", "s=cp:78,1F200", "c=cp:1F600"},
      {"opencypher", "RETURN text.capitalize($s) AS v", "s=cp:10428,62"},
      {"opencypher", "RETURN text.capitalize($s) AS v", "s=cp:436,62"},
      {"opencypher", "RETURN text.capitalizeAll($s) AS v", "s=cp:10428,20,10429"},
      {"opencypher", "RETURN text.decapitalize($s) AS v", "s=cp:10400,61"},
      {"opencypher", "RETURN text.decapitalizeAll($s) AS v", "s=cp:10400,20,10401"},
      {"opencypher", "RETURN text.camelCase($s) AS v", "s=cp:20000,20001,78"},
      {"opencypher", "RETURN text.camelCase($s) AS v", "s=cp:4E00,4E01,78"},
      {"opencypher", "RETURN text.snakeCase($s) AS v", "s=cp:20000,20001,78"},
      {"opencypher", "RETURN text.snakeCase($s) AS v", "s=cp:4E00,4E01,78"},
      {"opencypher", "RETURN text.upperCamelCase($s) AS v", "s=cp:20000,20001,78"},
      {"opencypher", "RETURN text.upperCamelCase($s) AS v", "s=cp:4E00,4E01,78"},
      {"opencypher", "RETURN replace($s, '', '-') AS v", "s=cp:61,1F600"},
      {"opencypher", "RETURN text.replace($s, '', '-') AS v", "s=cp:61,1F600"},
      {"opencypher", "RETURN text.split($s, '') AS v", "s=cp:61,1F600"},
      {"opencypher", "RETURN split($s, '') AS v", "s=cp:61,1F600"},
      {"opencypher", "RETURN text.split($s, $c) AS v", "s=cp:61,1F600", "c=cp:1F600"},
      {"opencypher", "RETURN split($s, $c) AS v", "s=cp:61,1F600", "c=cp:1F600"},
      {"sql", "SELECT :s.split(:c) AS v", "s=cp:61,1F600", "c=cp:1F600"},
      {"sql", "SELECT 'a,'.split(',') AS v"},
      {"opencypher", "RETURN split('a,', ',') AS v"},
      {"sql", "SELECT :s.split('') AS v", "s=cp:61,1F600"},
      {"sql", "SELECT text.split(:s, :c) AS v", "s=cp:61,1F600", "c=cp:1F600"},
      {"sql", "SELECT :s.replace('', '-') AS v", "s=cp:61,1F600"},
      {"sql", "SELECT s.split('') AS v FROM T"},
    };
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion() + " build " + a[1] + " java " + System.getProperty("java.version"));
    for (String[] q : qs) {
      Map<String, Object> params = new LinkedHashMap<>(); StringBuilder pd = new StringBuilder();
      for (int i = 2; i < q.length; i++) {
        String[] kv = q[i].split("=", 2); Object v = kv[1];
        if (kv[1].startsWith("cp:")) v = u(Arrays.stream(kv[1].substring(3).split(",")).mapToInt(x -> Integer.parseInt(x, 16)).toArray());
        params.put(kv[0], v); pd.append(i > 2 ? ", " : "").append(kv[0]).append('=').append(esc(v));
      }
      String res;
      try (ResultSet rs = db.query(q[0], q[1], params)) {
        res = rs.hasNext() ? esc(rs.next().<Object>getProperty("v")) : "(no rows)";
      } catch (Exception e) { res = "ERR " + e.getClass().getSimpleName(); }
      System.out.println("RESULT " + q[0] + " | " + q[1] + " | " + pd + " | " + res);
    }
    db.drop();
  }
}
