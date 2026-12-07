package repro;

import org.graalvm.nativeimage.IsolateThread;
import org.graalvm.nativeimage.c.function.CEntryPoint;
import org.graalvm.nativeimage.c.type.CCharPointer;
import org.graalvm.nativeimage.c.type.CTypeConversion;

/** Shared-library variant: one @CEntryPoint, as the bindings' native glue exposes its functions. */
public final class ReproLib {
  private ReproLib() {
  }

  @CEntryPoint(name = "repro_strlen")
  public static long reproStrlen(final IsolateThread thread, final CCharPointer text) {
    return Common.strlenOf(CTypeConversion.toJavaString(text));
  }
}
