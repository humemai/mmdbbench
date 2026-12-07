Addendum on **Lance** (the format under LanceDB), which the table above understated:

- License and activity: Apache-2.0, released often (v14.0.2 on 2026-10-29).
- Java access today: JNI bindings in the repo, published as `org.lance:lance-core` on Maven Central (15.0.0-beta.8, 2026-11-02).
- Fit: its vector indexes are IVF-based (IVF-PQ and related) and live inside the Lance file format with its own transactions and manifests, so, like Zvec, it would be a rebuildable side index, not something inside ArcadeDB's pages.
- Evidence: no independent benchmark includes it yet, so a library-level run would give the first neutral numbers.

We would add it to round 2 next to FAISS and DiskANN, unless you would rather see it earlier.
