import org.graalvm.nativeimage.IsolateThread;
import org.graalvm.nativeimage.c.function.CEntryPoint;

/**
 * Minimal shared-library entry points for the --pgo-instrument question.
 * pgorepro_work: a loop with a few data-dependent branches, so there is something to profile.
 * pgorepro_exit: System.exit(status), the one documented way a Java process ends and runs its shutdown hooks.
 */
public final class Lib {
    private Lib() {}

    @CEntryPoint(name = "pgorepro_work")
    public static long work(IsolateThread thread, int rounds) {
        long acc = 17;
        for (int i = 0; i < rounds; i++) {
            if ((i & 7) == 0) {
                acc = acc * 31 + i;
            } else if ((i % 3) == 0) {
                acc ^= (acc >>> 5) + i;
            } else if ((i % 11) == 0) {
                acc += hot(i);
            } else {
                acc += i;
            }
        }
        return acc;
    }

    private static long hot(int i) {
        long x = i;
        for (int k = 0; k < 4; k++) {
            x = (x << 1) ^ (x >>> 3) ^ k;
        }
        return x;
    }

    @CEntryPoint(name = "pgorepro_exit")
    public static void exit(IsolateThread thread, int status) {
        System.exit(status);
    }
}
