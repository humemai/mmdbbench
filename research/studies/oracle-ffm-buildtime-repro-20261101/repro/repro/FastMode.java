/*
 * Same role as io.github.jbellis.jvector.vector.cnative.FastMode in the bindings: a static final int read from a builder
 * system property (-J-Dfastops.mode=N). Initialized at build time, so the value is the builder's.
 * 0 = no handle (control), 1 = unbound critical handle (the failing pattern), 2 = handle bound at run time (jextract style),
 * 3 = unbound handle without Linker.Option.critical, 4 = handle bound to the symbol at build time.
 */
package repro;

final class FastMode {
  static final int MODE = Integer.getInteger("fastops.mode", 0);

  private FastMode() {
  }
}
