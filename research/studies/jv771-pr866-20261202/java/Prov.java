package io.github.jbellis.jvector.bench;

import io.github.jbellis.jvector.vector.VectorizationProvider;

import java.io.IOException;
import java.io.InputStream;
import java.io.RandomAccessFile;
import java.lang.reflect.Method;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.HexFormat;
import java.util.TreeMap;

/**
 * jv771: one line that says what this JVM really runs: the provider, its vector class, the Highway tier, the jvector jar the classes came
 * from, and every library named libjvector* with executable code mapped (/proc/self/maps). 4.0.2 deletes the file it extracts from the
 * jar right after loading, so the file cannot be hashed: instead the mapped code (/proc/self/mem) is compared byte for byte with the
 * jar's libjvector-x86_64.so, and the line carries that resource's SHA-256, or MISMATCH. study.py checks the line of every JVM.
 */
public final class Prov {
    private Prov() {}

    private static boolean sameCode(String range, long offset, byte[] file) throws IOException {
        String[] ends = range.split("-");
        long start = Long.parseUnsignedLong(ends[0], 16);
        int n = (int) Math.min(Long.parseUnsignedLong(ends[1], 16) - start, file.length - offset);
        if (n <= 0) {
            return false;
        }
        byte[] mapped = new byte[n];
        try (RandomAccessFile mem = new RandomAccessFile("/proc/self/mem", "r")) {
            mem.seek(start);
            mem.readFully(mapped);
        }
        return Arrays.equals(mapped, 0, n, file, (int) offset, (int) offset + n);
    }

    public static void print(String program, int dim) {
        try {
            VectorizationProvider vp = VectorizationProvider.getInstance();
            String vector = vp.getVectorTypeSupport().createFloatVector(dim).getClass().getSimpleName();
            String isa = "none";
            if (vp.getClass().getSimpleName().equals("NativeVectorizationProvider")) {
                Object support = vp.getVectorUtilSupport();
                Method m = support.getClass().getMethod("getActiveIsa");
                m.setAccessible(true);
                isa = String.valueOf(m.invoke(support)).replace(' ', '_');
            }
            TreeMap<String, Boolean> libs = new TreeMap<>(); // mapped path -> its code equals the jar's library
            byte[] bundled = null;
            for (String line : Files.readAllLines(Path.of("/proc/self/maps"))) {
                String[] f = line.split(" +", 6); // range perms offset device inode path
                if (f.length < 6 || !f[1].contains("x")) {
                    continue;
                }
                String path = f[5].replace(" (deleted)", "");
                if (!path.substring(path.lastIndexOf('/') + 1).startsWith("libjvector")) {
                    continue;
                }
                if (bundled == null) {
                    try (InputStream in = Prov.class.getClassLoader().getResourceAsStream("libjvector-x86_64.so")) {
                        bundled = in.readAllBytes();
                    }
                }
                libs.merge(path, sameCode(f[0], Long.parseLong(f[2], 16), bundled), Boolean::logicalAnd);
            }
            StringBuilder lib = new StringBuilder();
            for (var e : libs.entrySet()) {
                String sum = e.getValue() ? HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bundled)) : "MISMATCH";
                lib.append(lib.length() == 0 ? "" : ",").append(e.getKey()).append('@').append(sum);
            }
            Path jar = Path.of(VectorizationProvider.class.getProtectionDomain().getCodeSource().getLocation().toURI());
            System.out.println("PROV program=" + program + " dim=" + dim + " provider=" + vp.getClass().getSimpleName() + " vector=" + vector
                    + " isa=" + isa + " property=" + System.getProperty("jvector.vectorization_provider") + " jar=" + jar.getFileName()
                    + " libs=" + (lib.length() == 0 ? "none" : lib) + " java=" + System.getProperty("java.runtime.version")
                    + " cpus=" + Runtime.getRuntime().availableProcessors());
        } catch (Exception e) {
            throw new IllegalStateException("provenance failed", e);
        }
    }
}
