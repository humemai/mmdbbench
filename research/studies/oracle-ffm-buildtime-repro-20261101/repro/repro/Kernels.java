/*
 * Same pattern as io.github.jbellis.jvector.vector.cnative.FfmKernels (copied in ../../shim), with strlen from libc in place of
 * libjvector. UNBOUND is a static final MethodHandle from Linker.downcallHandle(FunctionDescriptor, Option...) created in the
 * static initializer of a class that is initialized at build time; the symbol address is the first invokeExact argument.
 */
package repro;

import java.lang.foreign.AddressLayout;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandle;

final class Kernels {
  // the same open-ended pointer layout as the bindings' descriptor
  private static final AddressLayout PTR = ValueLayout.ADDRESS
      .withTargetLayout(MemoryLayout.sequenceLayout(Long.MAX_VALUE, ValueLayout.JAVA_BYTE));
  private static final FunctionDescriptor DESC = FunctionDescriptor.of(ValueLayout.JAVA_LONG, PTR);

  /** mode 1: built at build time, no symbol yet, critical (no thread state transition) */
  static final MethodHandle UNBOUND = FastMode.MODE == 1 ? Linker.nativeLinker().downcallHandle(DESC, Linker.Option.critical(true)) : null;

  /** mode 3: as UNBOUND but a regular (non-critical) downcall */
  static final MethodHandle UNBOUND_NOCRIT = FastMode.MODE == 3 ? Linker.nativeLinker().downcallHandle(DESC) : null;

  /** mode 4: bound at build time to the strlen address of the builder process (the address is not valid in the image: the build must not crash, a run would) */
  static final MethodHandle BUILDBOUND = FastMode.MODE == 4
      ? Linker.nativeLinker().downcallHandle(Linker.nativeLinker().defaultLookup().find("strlen").orElseThrow(), DESC)
      : null;

  private static final MethodHandle[] BOUND = new MethodHandle[1];

  private Kernels() {
  }

  static long strlen(final MemorySegment symbol, final MemorySegment s) {
    try {
      if (FastMode.MODE == 1)
        return (long) UNBOUND.invokeExact(symbol, s);
      if (FastMode.MODE == 3)
        return (long) UNBOUND_NOCRIT.invokeExact(symbol, s);
      if (FastMode.MODE == 4)
        return (long) BUILDBOUND.invokeExact(s);
      MethodHandle h = BOUND[0];
      if (h == null)
        BOUND[0] = h = Linker.nativeLinker().downcallHandle(symbol, DESC, Linker.Option.critical(true));
      return (long) h.invokeExact(s);
    } catch (final Throwable t) {
      throw new AssertionError("should not reach here", t);
    }
  }
}
