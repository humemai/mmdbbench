package repro;

import java.lang.foreign.Arena;
import java.lang.foreign.Linker;
import java.lang.foreign.MemorySegment;

/** The run-time half: look strlen up in libc, hand a C string to the kernel. Shared by the executable and the shared library. */
public final class Common {
  private Common() {
  }

  public static long strlenOf(final String text) {
    final MemorySegment symbol = Linker.nativeLinker().defaultLookup().find("strlen").orElseThrow();
    try (Arena arena = Arena.ofConfined()) {
      return Kernels.strlen(symbol, arena.allocateFrom(text));
    }
  }
}
