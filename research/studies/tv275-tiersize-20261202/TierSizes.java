package ai.humem.tiervec;

import java.io.PrintWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeSet;

/**
 * Ranks 2 and 6 of docs/TIER-POLICY.md (humemai/tiervec#275), one cell (data, rows) in one JVM: the exact tail scan in fp32 (twice, the
 * second as an A/A arm) and in SQ8 with rescore factors 2, 5 and 10 ({@link FlatIndex}), and one sealed HNSW graph with the default
 * parameters at the beam widths around the first that reaches recall@10 of 0.95 and of 0.99. One search thread. Not in the library: a
 * program of the private kit, which changes nothing in it. PREREG.md has the rules.
 */
public final class TierSizes {
    private static final int K = 10;
    private static final int[] GRID = {10, 12, 14, 16, 20, 24, 28, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 384, 448, 512, 640, 768, 1024};
    private static final double[] TARGETS = {0.95, 0.99};
    private static long sink;

    private TierSizes() {}

    private interface Search {
        Hit[] run(float[] q);
    }

    private record Arm(String name, int ef, Search search) {}

    public static void main(String[] args) throws Exception {
        Map<String, String> o = new LinkedHashMap<>(Map.of("data", "", "dim", "0", "rows", "0", "round", "1", "out", "", "queries", "1000",
                "passes", "3", "warmup-s", "4", "arm-s", "0.3"));
        for (int i = 0; i < args.length; i += 2) {
            String name = args[i].startsWith("--") ? args[i].substring(2) : "";
            if (!o.containsKey(name) || i + 1 >= args.length) throw new IllegalArgumentException("unknown option or missing value: " + args[i]);
            o.put(name, args[i + 1]);
        }
        int rows = Integer.parseInt(o.get("rows")), nq = Integer.parseInt(o.get("queries")), round = Integer.parseInt(o.get("round"));
        int passes = Integer.parseInt(o.get("passes"));
        double warmupS = Double.parseDouble(o.get("warmup-s")), armS = Double.parseDouble(o.get("arm-s"));

        float[][] v, q;
        int dim;
        if (o.get("data").equals("gen")) {
            dim = Integer.parseInt(o.get("dim"));
            Bench.Gen gen = new Bench.Gen(dim, 42L, 100, 0.4f);
            v = new float[rows][];
            q = new float[nq][];
            for (int i = 0; i < rows; i++) v[i] = gen.vec(i);
            for (int i = 0; i < nq; i++) q[i] = gen.vec(1_000_000_000L + i);
        } else {
            RealData d = RealData.open(Path.of(o.get("data")));
            if (d.metric() != Metric.COSINE) throw new IllegalArgumentException("a cosine set is expected");
            dim = d.dim;
            v = d.readVectors(rows);
            q = d.readQueries(nq);
        }

        List<Arm> arms = new ArrayList<>();
        FlatIndex f32 = new FlatIndex(dim, Metric.COSINE);
        for (int i = 0; i < rows; i++) f32.add(i, v[i]);
        arms.add(new Arm("fp32", 0, x -> f32.search(x, K, null)));
        arms.add(new Arm("fp32-aa", 0, x -> f32.search(x, K, null)));
        for (int r : new int[] {2, 5, 10}) {
            FlatIndex sq = new FlatIndex(dim, Metric.COSINE, Quant.SQ8, r);
            for (int i = 0; i < rows; i++) sq.add(i, v[i]);
            arms.add(new Arm("sq8-r" + r, 0, x -> sq.search(x, K, null)));
        }
        long t0 = System.nanoTime();
        GraphIndex live = new GraphIndex(dim, Metric.COSINE, GraphIndex.Params.defaults());
        for (int i = 0; i < rows; i++) live.add(i, v[i]);
        long t1 = System.nanoTime();
        SealedGraph graph = live.seal();
        long t2 = System.nanoTime();

        long[][] truth = new long[nq][];
        for (int i = 0; i < nq; i++) truth[i] = ids(f32.search(q[i], K, null));

        double[] rec = new double[GRID.length];
        int swept = 0;
        int[] reach = {-1, -1};
        while (swept < GRID.length && reach[1] < 0) {
            int ef = GRID[swept];
            rec[swept] = recall(x -> graph.search(x, K, null, ef), q, truth);
            for (int t = 0; t < TARGETS.length; t++) if (reach[t] < 0 && rec[swept] >= TARGETS[t]) reach[t] = swept;
            swept++;
        }
        TreeSet<Integer> use = new TreeSet<>();
        for (int t = 0; t < TARGETS.length; t++) {
            if (reach[t] < 0) continue;
            use.add(reach[t]);
            if (reach[t] > 0) use.add(reach[t] - 1);
        }
        for (int i : use) {
            int ef = GRID[i];
            arms.add(new Arm("graph", ef, x -> graph.search(x, K, null, ef)));
        }

        try (PrintWriter out = new PrintWriter(Files.newBufferedWriter(Path.of(o.get("out")), StandardCharsets.UTF_8))) {
            out.printf(Locale.ROOT, "info\tjava=%s\tdim=%d\trows=%d\tqueries=%d%n", Runtime.version(), dim, rows, nq);
            out.printf(Locale.ROOT, "build\t%.3f\t%.3f%n", (t1 - t0) / 1e3 / rows, (t2 - t1) / 1e6);
            for (int t = 0; t < TARGETS.length; t++) {
                out.printf(Locale.ROOT, "target\t%s\t%d\t%d%n", TARGETS[t], reach[t] < 0 ? -1 : GRID[reach[t]], reach[t] <= 0 ? -1 : GRID[reach[t] - 1]);
            }
            double[] armRecall = new double[arms.size()];
            for (int a = 0; a < arms.size(); a++) armRecall[a] = recall(arms.get(a).search, q, truth);

            long begin = System.nanoTime();
            for (int w = 0; w < 2 || System.nanoTime() - begin < warmupS * 1e9; w++) {
                for (Arm a : arms) for (float[] x : q) sink += a.search.run(x).length;
            }
            long[] times = new long[1 << 22];
            for (int p = 0; p < passes; p++) {
                int turn = round - 1 + p;
                for (int j = 0; j < arms.size(); j++) {
                    int k = (j + turn) % arms.size();
                    int a = turn % 2 == 0 ? k : arms.size() - 1 - k;
                    Arm arm = arms.get(a);
                    int n = 0;
                    long start = System.nanoTime();
                    do { // whole sets of queries, at least one, until the arm has run arm-s seconds
                        for (int i = 0; i < nq && n < times.length; i++) {
                            long s = System.nanoTime();
                            Hit[] h = arm.search.run(q[i]);
                            times[n++] = System.nanoTime() - s;
                            sink += h.length;
                        }
                    } while (System.nanoTime() - start < armS * 1e9 && n + nq <= times.length);
                    Arrays.sort(times, 0, n);
                    double mean = 0;
                    for (int i = 0; i < n; i++) mean += times[i];
                    out.printf(Locale.ROOT, "timed\t%s\t%d\t%d\t%.3f\t%.3f\t%.5f\t%d%n", arm.name, arm.ef, p,
                            (times[(n - 1) / 2] + times[n / 2]) / 2e3, mean / n / 1e3, armRecall[a], n);
                }
            }
            out.println("done\t" + sink);
            if (out.checkError()) throw new IllegalStateException("writing the result file failed");
        }
    }

    private static long[] ids(Hit[] h) {
        long[] r = new long[h.length];
        for (int i = 0; i < h.length; i++) r[i] = h[i].id();
        return r;
    }

    private static double recall(Search s, float[][] q, long[][] truth) {
        long found = 0, places = 0;
        for (int i = 0; i < q.length; i++) {
            long[] got = ids(s.run(q[i]));
            for (long t : truth[i]) {
                places++;
                for (long g : got) if (g == t) { found++; break; }
            }
        }
        return (double) found / places;
    }
}
