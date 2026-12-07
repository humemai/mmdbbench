// Reproducer through jvector 4.0.2 itself (no ArcadeDB): forces the Panama provider and calls VectorUtil.dotProduct, so that
// PanamaVectorUtilSupport.dotProductPreferred is compiled into the image.
//   native-image -O2 --no-fallback --add-modules=jdk.incubator.vector -cp jvector-4.0.2.jar:<its dependencies>:. JvDot
import io.github.jbellis.jvector.vector.VectorUtil;
import io.github.jbellis.jvector.vector.VectorizationProvider;
import io.github.jbellis.jvector.vector.types.VectorFloat;
import io.github.jbellis.jvector.vector.types.VectorTypeSupport;

public class JvDot {
  public static void main(String[] args) {
    System.setProperty("jvector.vectorization_provider", "panama");
    VectorizationProvider vp = VectorizationProvider.getInstance();
    VectorTypeSupport vts = vp.getVectorTypeSupport();
    float[] a = new float[128], b = new float[128];
    for (int i = 0; i < 128; i++) { a[i] = i; b[i] = 128 - i; }
    VectorFloat<?> va = vts.createFloatVector(a), vb = vts.createFloatVector(b);
    System.out.println("provider=" + vp.getClass().getName() + " dot=" + VectorUtil.dotProduct(va, vb));
  }
}
