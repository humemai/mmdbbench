<!-- REMOVE WHEN: the CRUD parity work (OPEN-ITEMS 161, DECISIONS #319) is finished and post3 is shipped, or dropped. PRIVATE: these files quote `.notes/`; never copy their text into a public issue or PR (public posts use numbers generated from the result files). -->
# CRUD parity of the Python bindings, both wheels (2026-11-14)

Three read-only agent reports, kept here so they outlive the session scratchpad. Each claim in them is marked READ FROM CODE, GUESS, FROM ROWS or a generated number; the generators are beside them.

| file | what | generator |
|---|---|---|
| `crud-matrix.md` | every create, read, update, delete path, per wheel: what is measured on which build, what is not, what is filed (35 rows, issue inventory, the study list) | `build_matrix.py`, `template.md` |
| `crud-audit.md` | boundary crossings and per-element work per path, ranked top 10 fixes (READ or GUESS, with file:line at origin/main 65e7c8f and the post2 tag) | read by an agent, no generator |
| `cell-paths.md` | which API paths each paper cell (13 embedded cells per wheel) uses in its timed section, glue share per cell, which cells could move on post3 | `build_cell_paths.py` |

Facts that decided things (2026-11-14): the native columnar readers were fixed by PR #331 (in post1 and post2, not in 26.11.1), so the #312 tables are a 26.11.1 baseline; nothing was ever measured native against JVM on post2; the paper cells read results only with `to_list` and `to_json_list`, so post3 can move paper cells only through the ingest family, one-row writes and transactions, and point reads (the one-row timers only in the relaxed durability class). Studies are post2 (A) against a pinned post3 candidate (B), never main (DECISIONS #319 addendum).
