// jvector 4.0.2 through VectorUtil with the provider chosen at run time (args[0]: default | panama | native), as the engine image does.
//   native-image -O2 --no-fallback --add-modules=jdk.incubator.vector -cp jvector-4.0.2.jar:<its dependencies>:. JvAll
import io.github.jbellis.jvector.vector.VectorUtil;
import io.github.jbellis.jvector.vector.VectorizationProvider;
import io.github.jbellis.jvector.vector.types.VectorFloat;
import io.github.jbellis.jvector.vector.types.VectorTypeSupport;

public class JvAll {
  public static void main(String[] args) {
    if (args.length > 0) System.setProperty("jvector.vectorization_provider", args[0]);
    VectorizationProvider vp = VectorizationProvider.getInstance();
    VectorTypeSupport vts = vp.getVectorTypeSupport();
    int n = args.length > 1 ? Integer.parseInt(args[1]) : 128;
    float[] a = new float[n], b = new float[n];
    for (int i = 0; i < n; i++) { a[i] = i; b[i] = n - i; }
    VectorFloat<?> va = vts.createFloatVector(a), vb = vts.createFloatVector(b);
    System.out.println("provider=" + vp.getClass().getName() + " dot=" + VectorUtil.dotProduct(va, vb)
        + " l2=" + VectorUtil.squareL2Distance(va, vb) + " cos=" + VectorUtil.cosine(va, vb));
  }
}
