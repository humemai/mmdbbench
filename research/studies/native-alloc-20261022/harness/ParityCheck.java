package org.humemai.nativelib;

import java.nio.charset.StandardCharsets;
import java.util.*;

/** New Json (bytes, cache, fast numbers, reused row map) must give the same values and the same entry order as the old tree parser. */
public class ParityCheck {
  static int fails;
  static void check(boolean ok, String msg) { if (!ok && fails++ < 10) System.out.println("FAIL " + msg); }

  public static void main(String[] a) {
    Random r = new Random(7);
    // numbers
    String[] fixed = { "0.1", "-0.0", "0.0", "5.0", "123456789.123456789", "9007199254740993.5", "1e5", "1E-7", "-12.5e3", "0.30000000000000004", "1.7976931348623157e308",
        "4.9e-324", "100000000000000000000", "-9223372036854775808", "9223372036854775807", "007", "-5", "12345678901234567", "0.000000000000000000001", "3.141592653589793" };
    for (String f : fixed) cmp("[" + f + "]");
    for (int k = 0; k < 2_000_000; k++) {
      double d = switch (k % 4) { case 0 -> r.nextDouble(); case 1 -> (r.nextInt(1_000_000) / 7.0); case 2 -> r.nextGaussian() * Math.pow(10, r.nextInt(12) - 4); default -> Math.round(r.nextDouble() * 1e6) / 1e3; };
      cmp("[" + Double.toString(d) + "]");
    }
    for (int k = 0; k < 500_000; k++) cmp("[" + (r.nextLong() >> r.nextInt(64)) + "]");
    // rows: random objects with 0..20 keys, escapes, unicode, nesting, tags
    String[] keys = new String[40];
    for (int k = 0; k < keys.length; k++) keys[k] = "key" + (k * 7919 % 101) + (k % 5 == 0 ? "\\u00e9\\n" : "");
    int rowsChecked = 0;
    for (int round = 0; round < 300; round++) {
      StringBuilder sb = new StringBuilder("[");
      int nrows = 1 + r.nextInt(300);
      for (int x = 0; x < nrows; x++) {
        if (x > 0) sb.append(", ");
        sb.append('{');
        int nk = r.nextInt(round % 7 == 0 ? 21 : 9);
        Set<String> used = new HashSet<>();
        for (int q = 0; q < nk; q++) {
          String key = keys[r.nextInt(keys.length)];
          if (!used.add(key)) continue;
          if (used.size() > 1) sb.append(", ");
          sb.append('"').append(key).append("\": ");
          switch (r.nextInt(8)) {
            case 0 -> sb.append(r.nextInt(100000));
            case 1 -> sb.append(r.nextDouble());
            case 2 -> sb.append("\"abc").append(r.nextInt(30)).append('"');
            case 3 -> sb.append("\"h\\u00e9llo \\\"q\\\" \\\\ \u00fc\u20ac\"");
            case 4 -> sb.append("[1, 2.5, \"x\", {\"n\": null}]");
            case 5 -> sb.append("{\"a\": {\"b\": [true, false]}}");
            case 6 -> sb.append("{\"\\u0001\": [\"D\", \"2024-05-06\"]}");
            default -> sb.append("null");
          }
        }
        sb.append('}');
      }
      sb.append(']');
      byte[] b = sb.toString().getBytes(StandardCharsets.UTF_8);
      List<Object> oldRows = (List<Object>) JsonOld.parse(new String(b, StandardCharsets.UTF_8));
      List<List<Map.Entry<String, Object>>> newRows = new ArrayList<>();
      Json.rows(b, b.length, row -> newRows.add(new ArrayList<>(row.entrySet().stream().map(e -> Map.entry(e.getKey(), e.getValue() == null ? "\u0000null" : e.getValue())).toList())));
      check(oldRows.size() == newRows.size(), "row count");
      for (int x = 0; x < oldRows.size(); x++) {
        List<Map.Entry<String, Object>> oldE = new ArrayList<>(((Map<String, Object>) oldRows.get(x)).entrySet().stream().map(e -> Map.entry(e.getKey(), e.getValue() == null ? "\u0000null" : e.getValue())).toList());
        check(oldE.equals(newRows.get(x)), "row " + x + " round " + round + "\n old " + oldE + "\n new " + newRows.get(x));
        rowsChecked++;
      }
      // padded payload above the cache threshold must give the same too
      Object whole = Json.parse(b, b.length, 0L, 0);
      check(String.valueOf(whole).equals(String.valueOf(JsonOld.parse(new String(b, StandardCharsets.UTF_8)))), "whole tree round " + round);
    }
    System.out.println("rows compared " + rowsChecked + ", failures " + fails);
  }

  static void cmp(String text) {
    Object o, n;
    try { o = JsonOld.parse(text); } catch (Throwable e) { o = e.getClass().getSimpleName(); }
    try { byte[] b = text.getBytes(StandardCharsets.UTF_8); n = Json.parse(b, b.length, 0L, 0); } catch (Throwable e) { n = e.getClass().getSimpleName(); }
    boolean ok = o instanceof List<?> lo && n instanceof List<?> ln
        ? (lo.get(0) instanceof Double d1 && ln.get(0) instanceof Double d2 ? Double.doubleToRawLongBits(d1) == Double.doubleToRawLongBits(d2) : Objects.equals(lo, ln))
        : Objects.equals(o, n);
    check(ok, text + " old=" + o + " new=" + n);
  }
}
