// Smaller variant: one zero accumulator, one fma loop, reduceLanes.  native-image -O2 --no-fallback --add-modules=jdk.incubator.vector DotMin
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

public class DotMin {
  static final VectorSpecies<Float> P = FloatVector.SPECIES_PREFERRED;

  static float dot(float[] a, float[] b) {
    FloatVector sum = FloatVector.zero(P);
    int i = 0;
    for (; i < P.loopBound(a.length); i += P.length())
      sum = FloatVector.fromArray(P, a, i).fma(FloatVector.fromArray(P, b, i), sum);
    return sum.reduceLanes(VectorOperators.ADD);
  }

  public static void main(String[] args) {
    float[] a = new float[128], b = new float[128];
    for (int i = 0; i < 128; i++) { a[i] = i; b[i] = 128 - i; }
    System.out.println("species=" + P.length() + " dot=" + dot(a, b));
  }
}
