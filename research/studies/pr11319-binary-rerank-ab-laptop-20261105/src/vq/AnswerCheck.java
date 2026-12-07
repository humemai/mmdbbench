package vq;

import com.arcadedb.database.RID;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.utility.Pair;

import java.io.BufferedWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.security.MessageDigest;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/** AnswerCheck: the answer check of the pr11319 study (README "Answer check"). Opens the prepared ArcadeDB arm through the SAME Arms.open the timed QueryBench uses, runs every query once at the given
 *  (ef, rerank), and writes one line per query: "qi id:distanceBits,id:distanceBits,..." (the top-10 dataset ids and Float.floatToRawIntBits of each returned distance, best first) to --out, then prints
 *  DIGEST <sha256 of the file> lines=<n>, the jar the engine class came from and whether the PR's new class com.arcadedb.index.vector.StoredVectorReader is on the classpath (A: false, B: true).
 *  Usage: AnswerCheck --arm ad-BINARY --dir DATASETDIR --work WORKDIR --nq N --ef E --rerank R --out FILE. Untimed; ad-* arms only (the raw result is the engine's List of Pair of RID and Float). */
public final class AnswerCheck {
  private AnswerCheck() { }

  @SuppressWarnings("unchecked")
  public static void main(final String[] args) throws Exception {
    final Map<String, String> a = new HashMap<>();
    for (int i = 0; i + 1 < args.length; i += 2) a.put(args[i].substring(2), args[i + 1]);
    final Arms.Spec s = Arms.spec(a.get("arm"));
    if (s.jv()) throw new IllegalArgumentException("AnswerCheck reads the engine's List<Pair<RID,Float>>: ad-* arms only");
    final int ef = Integer.parseInt(a.get("ef")), rr = Integer.parseInt(a.get("rerank")), nq = Integer.parseInt(a.getOrDefault("nq", "0"));
    final U.Data d = U.load(Paths.get(a.get("dir")), Arms.needsBase(s), nq);
    final Path out = Paths.get(a.get("out"));
    final MessageDigest md = MessageDigest.getInstance("SHA-256");
    int lines = 0;
    final Arms.Searcher sr = Arms.open(s, d, Paths.get(a.get("work")));
    try (BufferedWriter w = Files.newBufferedWriter(out, StandardCharsets.UTF_8)) {
      for (int qi = 0; qi < d.nq; qi++) {
        final Object raw = sr.search(qi, ef, rr);
        final List<Pair<RID, Float>> l = (List<Pair<RID, Float>>) raw;
        final int[] ids = sr.ids(raw);
        final StringBuilder sb = new StringBuilder().append(qi).append(' ');
        for (int i = 0; i < ids.length; i++) {
          if (i > 0) sb.append(',');
          sb.append(ids[i]).append(':').append(Float.floatToRawIntBits(l.get(i).getSecond()));
        }
        sb.append('\n');
        final String line = sb.toString();
        md.update(line.getBytes(StandardCharsets.UTF_8));
        w.write(line);
        lines++;
      }
    } finally {
      sr.close();
    }
    final StringBuilder hex = new StringBuilder();
    for (final byte b : md.digest()) hex.append(String.format("%02x", b));
    String jar = "unknown";
    try { jar = Paths.get(LSMVectorIndex.class.getProtectionDomain().getCodeSource().getLocation().toURI()).toString(); } catch (final Exception e) { }
    boolean hasReader = true;
    try { Class.forName("com.arcadedb.index.vector.StoredVectorReader"); } catch (final ClassNotFoundException e) { hasReader = false; }
    System.out.println("DIGEST " + hex + " lines=" + lines);
    System.out.println("ENGINE_JAR " + jar);
    System.out.println("HAS_StoredVectorReader " + hasReader);
    System.out.println("ANSWERCHECK ok arm=" + s.name + " ef=" + ef + " rerank=" + rr + " nq=" + d.nq);
  }
}
