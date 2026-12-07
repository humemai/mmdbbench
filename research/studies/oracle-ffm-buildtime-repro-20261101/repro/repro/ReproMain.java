package repro;

/** Executable variant: main only, no @CEntryPoint (built without --shared). */
public final class ReproMain {
  public static void main(final String[] args) {
    final String text = args.length > 0 ? args[0] : "hello-ffm";
    System.out.println("strlen(" + text + ") = " + Common.strlenOf(text));
  }
}
