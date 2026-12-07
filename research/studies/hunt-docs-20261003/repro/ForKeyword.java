import java.util.*;
import java.util.stream.*;

// java-select-api.adoc, "Vertex Traversal": the second example declares a variable named for.
public class ForKeyword {
  public static void main(String[] a) {
    List<String> names = List.of("Alice", "Bob");
    Set<String> for = names.stream()
        .map(n -> n.toUpperCase())
        .collect(Collectors.toSet());
    System.out.println(for);
  }
}
