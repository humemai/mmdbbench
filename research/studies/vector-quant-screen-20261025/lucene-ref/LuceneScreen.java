import java.io.*;
import java.nio.*;
import java.nio.channels.FileChannel;
import java.nio.file.*;
import java.util.*;
import java.util.regex.*;
import org.apache.lucene.codecs.Codec;
import org.apache.lucene.codecs.KnnVectorsFormat;
import org.apache.lucene.codecs.lucene104.Lucene104Codec;
import org.apache.lucene.codecs.lucene104.Lucene104HnswScalarQuantizedVectorsFormat;
import org.apache.lucene.codecs.lucene99.Lucene99HnswVectorsFormat;
import org.apache.lucene.document.Document;
import org.apache.lucene.document.KnnFloatVectorField;
import org.apache.lucene.index.*;
import org.apache.lucene.search.*;
import org.apache.lucene.store.MMapDirectory;
import org.apache.lucene.util.quantization.QuantizedByteVectorValues.ScalarEncoding;

/**
 * LuceneScreen: Apache Lucene vector quantizers as REFERENCE arms of the vector quantization screen (information only, untimed).
 * One JVM per arm. Usage: LuceneScreen --arm FP32|SQ8|SQ7|SQ4|BBQ1|BBQ2 --dir DATA --dataset NAME --sim EUCLIDEAN|COSINE --work WORKDIR
 * Index = one segment, HNSW M=32 (maxConn) beamWidth=100 like the screen; query = KnnFloatVectorQuery with k = N = max(10*max(R,1), E)
 * (E = the beam / numCandidates, the screen's efSearch; R = re-rank factor: R=0 keeps Lucene's own order of the quantized scores, R>0 re-scores the
 * N candidates with the full-precision vectors Lucene keeps in the same index, like jvector's rerankK). Prints `RESULT {json}` lines.
 * Lucene 10.5.2: Lucene104HnswScalarQuantizedVectorsFormat(ScalarEncoding, maxConn, beamWidth); FP32 = Lucene99HnswVectorsFormat(maxConn, beamWidth).
 */
public class LuceneScreen {
    static final String F = "v";
    static final int M = 32, BEAM = 100;

    static final class Npy {
        final int rows, cols; final String descr; final ByteBuffer data;
        Npy(String path) throws IOException {
            MappedByteBuffer mb;
            try (FileChannel ch = FileChannel.open(Path.of(path))) { mb = ch.map(FileChannel.MapMode.READ_ONLY, 0, ch.size()); }
            mb.order(ByteOrder.LITTLE_ENDIAN);
            int major = mb.get(6), hlen, off;
            if (major == 1) { hlen = (mb.get(8) & 0xff) | ((mb.get(9) & 0xff) << 8); off = 10; } else { hlen = mb.getInt(8); off = 12; }
            byte[] hb = new byte[hlen]; mb.get(off, hb);
            String h = new String(hb, "US-ASCII");
            Matcher d = Pattern.compile("'descr':\\s*'([^']+)'").matcher(h), s = Pattern.compile("\\((\\d+),\\s*(\\d+)\\)").matcher(h);
            if (!d.find() || !s.find() || h.contains("'fortran_order': True")) throw new IOException("unsupported npy header " + h);
            descr = d.group(1); rows = Integer.parseInt(s.group(1)); cols = Integer.parseInt(s.group(2));
            data = mb.slice(off + hlen, mb.capacity() - off - hlen).order(ByteOrder.LITTLE_ENDIAN);
        }
        float[] row(int i) { float[] r = new float[cols]; data.asFloatBuffer().get(i * cols, r); return r; }
        int[] irow(int i) {
            int[] r = new int[cols];
            for (int j = 0; j < cols; j++) r[j] = descr.endsWith("i8") ? (int) data.getLong((i * cols + j) * 8) : data.getInt((i * cols + j) * 4);
            return r;
        }
    }

    static KnnVectorsFormat format(String arm) {
        switch (arm) {
            case "FP32": return new Lucene99HnswVectorsFormat(M, BEAM);
            case "SQ8": return new Lucene104HnswScalarQuantizedVectorsFormat(enc("UNSIGNED_BYTE"), M, BEAM);
            case "SQ7": return new Lucene104HnswScalarQuantizedVectorsFormat(enc("SEVEN_BIT"), M, BEAM);
            case "SQ4": return new Lucene104HnswScalarQuantizedVectorsFormat(enc("PACKED_NIBBLE"), M, BEAM);
            case "BBQ1": return new Lucene104HnswScalarQuantizedVectorsFormat(enc("SINGLE_BIT_QUERY_NIBBLE"), M, BEAM);
            case "BBQ2": return new Lucene104HnswScalarQuantizedVectorsFormat(enc("DIBIT_QUERY_NIBBLE"), M, BEAM);
            default: throw new IllegalArgumentException("unknown arm " + arm);
        }
    }
    static ScalarEncoding enc(String name) {
        try { return ScalarEncoding.valueOf(name); }
        catch (IllegalArgumentException e) { throw new IllegalArgumentException("no ScalarEncoding " + name + "; have " + Arrays.toString(ScalarEncoding.values())); }
    }

    static long vmhwm() throws IOException {
        for (String l : Files.readAllLines(Path.of("/proc/self/status"))) if (l.startsWith("VmHWM:")) return Long.parseLong(l.split("\\s+")[1]) * 1024;
        return -1;
    }
    static long heapAfterGc() { System.gc(); System.gc(); Runtime r = Runtime.getRuntime(); return r.totalMemory() - r.freeMemory(); }
    static void emit(String json) { System.out.println("RESULT " + json); System.out.flush(); }

    public static void main(String[] args) throws Exception {
        Map<String, String> o = new HashMap<>();
        for (int i = 0; i + 1 < args.length; i += 2) o.put(args[i].substring(2), args[i + 1]);
        String arm = o.get("arm"), ds = o.get("dataset");
        VectorSimilarityFunction sim = o.get("sim").equals("EUCLIDEAN") ? VectorSimilarityFunction.EUCLIDEAN : VectorSimilarityFunction.DOT_PRODUCT;   // COSINE on unit vectors = dot
        Npy base = new Npy(o.get("dir") + "/base.npy"), q = new Npy(o.get("dir") + "/q.npy"), gt = new Npy(o.get("dir") + "/gt.npy");
        int n = base.rows, dim = base.cols, nq = Math.min(q.rows, Integer.parseInt(System.getenv().getOrDefault("NQ", "1000000")));   // NQ only for smokes
        Path work = Path.of(o.get("work"), ds, "lucene-" + arm);
        if (Files.exists(work)) try (var st = Files.walk(work)) { st.sorted(Comparator.reverseOrder()).forEach(p -> p.toFile().delete()); }
        Files.createDirectories(work);
        String common = String.format(Locale.ROOT, "\"engine\":\"lucene\",\"lucene\":\"%s\",\"dataset\":\"%s\",\"n\":%d,\"dim\":%d,\"arm\":\"%s\",\"sim\":\"%s\"",
            org.apache.lucene.util.Version.LATEST, ds, n, dim, arm, sim);
        KnnVectorsFormat fmt = format(arm);
        Codec codec = new Lucene104Codec() { @Override public KnnVectorsFormat getKnnVectorsFormatForField(String f) { return fmt; } };
        long t0 = System.nanoTime();
        try (MMapDirectory dir = new MMapDirectory(work)) {
            TieredMergePolicy tmp = new TieredMergePolicy(); tmp.setNoCFSRatio(0.0);
            IndexWriterConfig cfg = new IndexWriterConfig().setCodec(codec).setUseCompoundFile(false)
                .setRAMBufferSizeMB(Runtime.getRuntime().maxMemory() / 1048576.0 * 0.6).setMergeScheduler(new SerialMergeScheduler())
                .setMergePolicy(tmp);
            try (IndexWriter w = new IndexWriter(dir, cfg)) {
                for (int i = 0; i < n; i++) { Document d = new Document(); d.add(new KnnFloatVectorField(F, base.row(i), sim)); w.addDocument(d); }
                w.forceMerge(1); w.commit();
            }
            double buildS = (System.nanoTime() - t0) / 1e9;
            long total = 0; StringBuilder files = new StringBuilder();
            try (var st = Files.list(work)) {
                for (Path p : (Iterable<Path>) st.sorted()::iterator) {
                    String nm = p.getFileName().toString(); if (nm.startsWith("segments") || nm.equals("write.lock")) continue;
                    long sz = Files.size(p); total += sz; String ext = nm.substring(nm.lastIndexOf('.') + 1);
                    files.append(files.length() > 0 ? "," : "").append('"').append(ext).append("\":").append(sz);
                }
            }
            long hwmBuild = vmhwm();
            emit(String.format(Locale.ROOT, "{%s,\"phase\":\"build\",\"build_s\":%.2f,\"db_bytes\":%d,\"files\":{%s},\"fmt\":\"%s\",\"vmhwm_after_build\":%d,\"heap_after_build_gc\":%d}",
                common, buildS, total, files, fmt, hwmBuild, heapAfterGc()));

            try (DirectoryReader rd = DirectoryReader.open(dir)) {
                if (rd.leaves().size() != 1 || rd.maxDoc() != n) throw new IllegalStateException("segments " + rd.leaves().size() + " maxDoc " + rd.maxDoc());
                IndexSearcher is = new IndexSearcher(rd);
                FloatVectorValues fvv = rd.leaves().get(0).reader().getFloatVectorValues(F);
                float[][] qs = new float[nq][]; int[][] truth = new int[nq][];
                for (int i = 0; i < nq; i++) { qs[i] = q.row(i); truth[i] = gt.irow(i); }
                int[] rs = arm.equals("FP32") ? new int[] {0} : new int[] {0, 5, 10};
                for (int r : rs) for (int e : new int[] {10, 20, 50, 100, 200, 400}) {
                    int cand = Math.max(10 * Math.max(r, 1), e); long hit = 0;
                    for (int qi = 0; qi < nq; qi++) {
                        ScoreDoc[] sd = is.search(new KnnFloatVectorQuery(F, qs[qi], cand), cand).scoreDocs;
                        int[] ids = new int[sd.length]; float[] sc = new float[sd.length];
                        for (int j = 0; j < sd.length; j++) { ids[j] = sd[j].doc; sc[j] = r > 0 ? sim.compare(qs[qi], fvv.vectorValue(ids[j])) : sd[j].score; }
                        Integer[] ord = new Integer[sd.length]; for (int j = 0; j < ord.length; j++) ord[j] = j;
                        final float[] fsc = sc; Arrays.sort(ord, (x, y) -> Float.compare(fsc[y], fsc[x]));
                        Set<Integer> top = new HashSet<>(); for (int j = 0; j < Math.min(10, ord.length); j++) top.add(ids[ord[j]]);
                        for (int t : truth[qi]) if (top.contains(t)) hit++;
                    }
                    emit(String.format(Locale.ROOT, "{%s,\"phase\":\"query\",\"rerank\":%d,\"ef\":%d,\"cand\":%d,\"recall10\":%.4f}", common, r, e, cand, hit / (10.0 * nq)));
                }
                emit(String.format(Locale.ROOT, "{%s,\"phase\":\"mem\",\"vmhwm_after_build\":%d,\"vmhwm_after_query\":%d,\"heap_after_query_gc\":%d}", common, hwmBuild, vmhwm(), heapAfterGc()));
            }
        }
        System.out.println("ARMDONE");
    }
}
