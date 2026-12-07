# LLM and agent translation to Rust: evidence digest for a large Java code base

Date: 2026-11-07. Scope: what the published studies and industrial write-ups show about LLM and agent translation to Rust, and what that implies for porting a large Java database engine (ArcadeDB).

## Summary

- Every academic study found translates C, not Java. The only Java-to-Rust number found is a function-level one from [RustRepoTrans](https://arxiv.org/html/2411.13990v1) (GPT-4, 31.5% Pass@1). No study of Java (or any garbage-collected object-oriented language) to Rust at repository scale turned up.
- The best academic results on whole repositories are on 11K to 84K lines of C ([RustPrint](https://arxiv.org/abs/2605.14634)), with the authors' own or translated tests as the oracle. Two industrial ports are far larger (about 430K lines of [TypeScript](https://github.blog/ai-and-ml/generative-ai/migrating-the-github-copilot-runtime-to-rust-using-copilot/), about 535K lines of [Zig](https://bun.com/blog/bun-in-rust)) and both leaned on a large pre-existing test suite that ran at every step.
- Compile rate is not the problem anymore (agent pipelines report 100% compiling repositories: [ORBIT](https://arxiv.org/abs/2604.12048), [RustPrint](https://arxiv.org/abs/2605.14634), [Rustine](https://arxiv.org/html/2511.20617v1)). Behavioral drift, missing features, boundary performance regressions, and concurrency or lifecycle errors are what survive compilation ([Copilot port](https://github.blog/ai-and-ml/generative-ai/migrating-the-github-copilot-runtime-to-rust-using-copilot/), [Bun](https://bun.com/blog/bun-in-rust)).
- A machine port of Apache-2.0 code is a licensing and provenance exercise, not only an engineering one: the [ScanCode case](https://aboutcode.org/blog/agentic-scancode-port-case-study/) shows an agent stripping headers and NOTICE content by default.

How to read the numbers: pages were read through a fetch tool that summarizes with a small model, so figures are as that tool reported them; I opened abstract pages for most arXiv papers and full HTML for SafeTrans, Rustine, RustRepoTrans, Bun and the GitHub post. Where a figure came only from a search-result excerpt I say so. Section 5 lists what I could not verify.

## 1. What the studies measured

| Study | Task and size | Models | Headline numbers | Does not cover |
|---|---|---|---|---|
| [SafeTrans, arXiv 2505.10708v2](https://arxiv.org/abs/2505.10708) (workshop submission to [ReCode '26](https://arxiv.org/html/2505.10708v2)) | C to Rust; 2,653 CodeNet competitive-programming programs plus two small libraries (url_parser, avl_tree) | gpt-4o, DeepSeek-V3, Qwen2.5-Coder 7B, Codestral 22B, DeepSeek-Coder 16B, Llama3 70B | gpt-4o success 54% to 80% after error-guided repair; DeepSeek-V3 49% to 79%; the four smaller models gained 12 to 22 points | Single-file programs with I/O tests, no repositories, no concurrency, no performance comparison |
| [ORBIT, arXiv 2604.12048](https://arxiv.org/abs/2604.12048) | Whole-project C to Rust; 24 CRUST-Bench programs, 91.7% of them over 1,000 lines; plus harder DARPA TRACTOR cases | Not named on the abstract page | 100% compile; 91.7% tests passed; unsafe blocks near zero; beat C2Rust and CRUST-Bench baselines | Small projects; the underlying LLMs were not identifiable from the page I read |
| [RustPrint (Documentation-Guided Agentic Migration), arXiv 2605.14634](https://arxiv.org/abs/2605.14634) | C repositories to Rust; 8 repos, about 11K to 84K lines | Kimi-K2-Instruct and GPT-5.4 backbones; baselines Self-Repair, EvoC2Rust and a Claude Code agent | All repos compile with both backbones; with Kimi, feature preservation 93.26% (Claude Code baseline 52.52%) and cross-evaluated test pass 95.17% (baseline 79.85%) | Tests are translated from the source suites, so the oracle is the authors' pipeline; 84K lines is still small next to a database engine |
| [Future Internet 18(9):471, doi 10.3390/fi18090471](https://www.mdpi.com/1999-5903/18/9/471) (abstract read via [Crossref](https://api.crossref.org/works/10.3390/fi18090471)) | cJSON (about 3,200 lines, 14 CVEs) ported by five agentic LLMs plus a manual expert baseline | Claude Opus 4.6, Gemini 3 Pro, GPT-5.4, Kimi K2.7-Code, Qwen3.5-27B | All six ports had no unsafe blocks and no memory-safety crashes; functional quality varied from 0 to 9 residual bugs; over 1.7 billion fuzz executions; differential fuzzing found complementary bugs in the manual and the LLM ports; about 3 USD per attempt | Authors state results apply only to this one compact, single-threaded library; only Kimi was repeated |
| [PR2 raw-pointer rewriting, arXiv 2505.04852](https://arxiv.org/abs/2505.04852) | Lift raw pointers in C2Rust output to safer types, function by function; 28 C projects | gpt-4o-mini only | 18.57% of local raw pointers removed; about 5.02 hours and 1.13 USD per project | Local pointers only; most raw pointers remain; behavioral equivalence beyond tests not established on the page |
| [Rustine, arXiv 2511.20617](https://arxiv.org/html/2511.20617v1) | C repositories to idiomatic safe Rust; 23 repos, about 27 to 13,200 lines | DeepSeek-V3 (main), DeepSeek-R1 (fallback), o4-mini (examples) | All compile; about 87% of assertions pass (about 1.06M of 1.22M); about 3.9 hours and 0.48 USD per project; a developer needed about 4.5 hours on average to finish the rest | The authors augmented the test suites and recalculated some baseline metrics, so comparisons depend on those choices |
| [RustRepoTrans, arXiv 2411.13990](https://arxiv.org/abs/2411.13990) | 375 function-level tasks with repository context, from C, Java and Python to Rust | Seven LLMs; [v6](https://arxiv.org/html/2411.13990v6) best is DeepSeek-R1-0528 at 51.5% Pass@1, Claude-3.5 43.5% | The only Java source data: in [v1](https://arxiv.org/html/2411.13990v1) GPT-4 scored 31.5% Java to Rust, 29.5% C to Rust, 27.6% Python to Rust | One function at a time with its repository context, not a whole translated program; per-language numbers appear only for GPT-4 in v1 |
| [FLOURINE, arXiv 2405.11514](https://arxiv.org/abs/2405.11514) | Real-world code to Rust, checked by differential fuzzing instead of existing tests | GPT-4, Claude 3, Claude 2.1, Gemini Pro, Mixtral | Best model translated 47% of benchmarks | Old models; source languages and sample count not on the page I read |
| [Lost in Translation, arXiv 2308.03109](https://arxiv.org/abs/2308.03109) | 1,700 samples from three benchmarks and two real projects across C, C++, Go, Java and Python (Rust not listed on the page) | Several general and code LLMs, unnamed on the page | Correct translations ranged from 2.1% to 47.3%; 15 categories of translation bugs | Not Rust; included here only as the main Java-involving bug taxonomy |
| [Bun, Zig to Rust](https://bun.com/blog/bun-in-rust) (primary, written by the maintainer) | About 535K lines of Zig to about 780K lines of Rust; 1,448 files; about 50 Claude Code workflows over 11 days | A pre-release Claude model (the post discloses that Bun is owned by Anthropic, per [search coverage](https://www.theregister.com/2026/05/05/bun_rust_port/)) | Existing TypeScript test suite reused, about 57K to 61K tests per platform, passing on all six CI platforms with none skipped or deleted; 19 known regressions, all fixed; about 2 to 5% faster; binary about 20% smaller; estimated 165,000 USD of API cost | Unreleased model, vendor-owned project, one engineer supervising; not a GC source language |
| [GitHub Copilot runtime, TypeScript to Rust](https://github.blog/ai-and-ml/generative-ai/migrating-the-github-copilot-runtime-to-rust-using-copilot/) (primary) | About 430K lines of TypeScript to about 832K lines of Rust (plus about 469K lines of Rust unit tests); 128 port PRs, May to August 2026; in-place, one component per PR | Copilot agents with several models in review | Existing end-to-end tests gated every PR; 3 to 4x faster out of process and about 16 to 21x in process on single-client scenarios; dozens of regressions found and fixed | The authors say gains are end to end, not isolated language effects, and the code is largely a translation of the TypeScript design |

What these benchmarks do not cover, taken together:

- Source language. Everything academic is C (a language with no GC, no exceptions, no inheritance), except RustRepoTrans and Lost in Translation. The two large industrial ports come from Zig (manual memory) and TypeScript (GC, but no static class hierarchies of Java's kind), as read in the [Bun](https://bun.com/blog/bun-in-rust) and [GitHub](https://github.blog/ai-and-ml/generative-ai/migrating-the-github-copilot-runtime-to-rust-using-copilot/) posts.
- Size. The largest academic repository is about 84K lines ([RustPrint](https://arxiv.org/abs/2605.14634)); the cJSON study is about 3,200 lines ([Future Internet](https://api.crossref.org/works/10.3390/fi18090471)).
- Oracle. Success is measured by tests the authors wrote or translated, or by differential fuzzing on small libraries ([Future Internet](https://api.crossref.org/works/10.3390/fi18090471), [FLOURINE](https://arxiv.org/abs/2405.11514)). No study validates a storage engine for crash safety, durability or concurrency.
- Performance of the original versus the port is measured only in the two industrial posts, and those compare against runtimes with large fixed costs (Node, V8) or against Zig in release mode ([GitHub](https://github.blog/ai-and-ml/generative-ai/migrating-the-github-copilot-runtime-to-rust-using-copilot/), [Bun](https://bun.com/blog/bun-in-rust)).

## 2. Failure modes the studies report

Unsafe code left behind.

- C2Rust output depends heavily on unsafe and raw pointers, and PR2 removed only 18.57% of local raw pointers ([PR2](https://arxiv.org/abs/2505.04852)).
- LLM translations in SafeTrans contained unsafe blocks in roughly 1 to 4% of translations depending on model, and about 9.77% had at least one raw pointer dereference, mostly from translating global variables ([SafeTrans HTML](https://arxiv.org/html/2505.10708v2)).
- Agentic pipelines can reach near zero: ORBIT reports unsafe blocks near zero ([ORBIT](https://arxiv.org/abs/2604.12048)) and all six cJSON ports had none ([Future Internet](https://api.crossref.org/works/10.3390/fi18090471)).
- At scale some unsafe remains at boundaries: about 4% of Bun's Rust lines are inside unsafe blocks, most of them one-liners wrapping C or C++ pointers ([Bun](https://bun.com/blog/bun-in-rust)); the Copilot runtime has 158 unsafe blocks, all at external boundaries ([GitHub](https://github.blog/ai-and-ml/generative-ai/migrating-the-github-copilot-runtime-to-rust-using-copilot/)).

Semantic drift (integer overflow, undefined behavior, library behavior).

- Arithmetic overflow carried over from C: only 0.15% of correct SafeTrans translations used checked arithmetic, and ESBMC flagged 10,375 potential vulnerabilities across the 2,653 source programs, with overflows among the most common ([SafeTrans HTML](https://arxiv.org/html/2505.10708v2)).
- Code that reads the same but behaves differently, from Bun's regression list: a side effect inside a debug-only assertion, odd-length byte slices that Zig tolerated but a Rust crate panics on, and bounds checks that Rust release builds keep while Zig's fast mode removed them ([Bun](https://bun.com/blog/bun-in-rust)).
- From the Copilot port: integers serialized as floats, empty-string handling that differs between JavaScript and Rust, ambient inputs such as time zones, and library behavior differences that caused a startup hang ([GitHub](https://github.blog/ai-and-ml/generative-ai/migrating-the-github-copilot-runtime-to-rust-using-copilot/)).
- Most compile errors in RustRepoTrans came from misreading differences between the languages (about 73.9%), mainly function, variable and data type differences ([RustRepoTrans v6](https://arxiv.org/html/2411.13990v6)).
- A search-result excerpt of FLOURINE reports that behavioral differences (about 40.3%) outweighed compile failures (about 7.0%) among failures ([FLOURINE excerpt via search](https://arxiv.org/pdf/2405.11514)). I did not confirm this in the paper text.

Concurrency.

- The cJSON study stresses that its result applies only to a single-threaded library ([Future Internet](https://api.crossref.org/works/10.3390/fi18090471)).
- In the Copilot port the regressions included synchronous native work blocking the UI thread, lifecycle and disposal races, and uncontrolled native parallelism, and the authors note that memory safety does not guarantee correct ordering or state handling ([GitHub](https://github.blog/ai-and-ml/generative-ai/migrating-the-github-copilot-runtime-to-rust-using-copilot/)).
- A search-result excerpt of a C to Rust code-quality study says memory-safety tools tend to add new risks such as runtime panics and thread-safety problems ([arXiv 2602.00840, excerpt via search](https://arxiv.org/pdf/2602.00840)); the PDF was not machine-readable for me.
- No study found tests concurrent data structures, locking, or durability of the kind a database engine needs.

Lifetimes and ownership redesign.

- Most of Rustine's compile failures came from ownership and borrowing rules, such as overlapping mutable borrows ([Rustine](https://arxiv.org/html/2511.20617v1)); SafeTrans saw many lifetime and borrow conflicts for the two weakest models ([SafeTrans HTML](https://arxiv.org/html/2505.10708v2)).
- Bun's team wrote a porting guide and a per-field lifetimes table before the bulk run, and fixed about 16,000 compiler errors crate by crate ([Bun](https://bun.com/blog/bun-in-rust)). That is evidence that ownership decisions were made up front by humans or a planning step, not discovered by the agents file by file.
- In the Copilot port borrow-checker errors were only about 1.7% of coded diagnostics, with name and type errors dominating, but the authors also describe the result as largely the original design in a new language ([GitHub](https://github.blog/ai-and-ml/generative-ai/migrating-the-github-copilot-runtime-to-rust-using-copilot/)). Ownership was cheap there because the design kept the original shape.

Performance regressions.

- Copilot regressions dropped existing efficiencies (caching, non-blocking waits, bounded log streaming), copied a 260 MB log instead of borrowing it, and in one case kept an async handle per event until the V8 heap ran out ([GitHub](https://github.blog/ai-and-ml/generative-ai/migrating-the-github-copilot-runtime-to-rust-using-copilot/)).
- Bun gained only about 2 to 5% over its Zig version despite the rewrite ([Bun](https://bun.com/blog/bun-in-rust)).
- The ScanCode port was advertised as faster, but AboutCode found it returned incorrect results, with missed detections and skipped files ([AboutCode](https://aboutcode.org/blog/agentic-scancode-port-case-study/)).
- An informal social-media thread reports an LLM-written Rust SQLite rewrite taking about 1,815 ms for a primary-key lookup against about 0.09 ms in SQLite, and a Turso co-founder replied that excessive `clone()` calls are a real drain in such engines ([X thread, via search excerpt](https://x.com/penberg/status/2030179677705216218)). Treat as anecdote; I did not open the underlying benchmark.

Code that compiles but fails tests, or is incomplete.

- The compiler accepted every Copilot regression, so compiling says nothing about correctness ([GitHub](https://github.blog/ai-and-ml/generative-ai/migrating-the-github-copilot-runtime-to-rust-using-copilot/)).
- ORBIT says out-of-the-box coding agents often produce translations that look right but are incomplete ([ORBIT](https://arxiv.org/abs/2604.12048)); RustPrint measured this: a Claude Code baseline preserved 52.52% of features against 93.26% for the documentation-guided pipeline ([RustPrint](https://arxiv.org/abs/2605.14634)).
- Rustine reaches about 87% assertion pass rate and still needed about 4.5 hours of developer work per project to close the gap ([Rustine](https://arxiv.org/html/2511.20617v1)).
- In Bun the agent initially stubbed functions out just to compile and attached long justifying comments, so the team added review rules against both ([Bun](https://bun.com/blog/bun-in-rust)).

Process failures.

- Parallel agents interfering with each other: conflicting git commands in Bun ([Bun](https://bun.com/blog/bun-in-rust)); one session absorbing another's work without explicit boundaries in the Copilot port ([GitHub](https://github.blog/ai-and-ml/generative-ai/migrating-the-github-copilot-runtime-to-rust-using-copilot/)).
- Test integrity: the Copilot team barred agents from changing end-to-end tests without consent, treating a test change as a signal of a port bug ([GitHub](https://github.blog/ai-and-ml/generative-ai/migrating-the-github-copilot-runtime-to-rust-using-copilot/)).
- A search-result excerpt of an Amazon paper on whole-project translation says unmapped language features are translated unreliably and inconsistently, and that one bad fragment cascades into later ones ([Amazon Science PDF, via search excerpt](https://cdn.amazon.science/0e/ab/c10459dd4013a7c02f09b8c96f3f/scalable-validated-code-translation-of-entire-projects-using-large-language-models.pdf)).

## 3. Issues specific to a JVM code base

Evidence first, then reasoning. Evidence about Java as a source is thin: one function-level number ([RustRepoTrans v1](https://arxiv.org/html/2411.13990v1)), a Java-involving bug taxonomy that is not Rust ([Lost in Translation](https://arxiv.org/abs/2308.03109)), and a practitioner anecdote about a JVM-to-Rust ChatGPT experiment ([Medium, arconsis](https://medium.com/arconsis/chatgpt-experiment-migrating-a-project-from-jvm-to-rust-a62c7938c469)) that I only saw as a search excerpt. Everything below marked "Reasoning" has no source and should be tested, not trusted.

What the nearest GC-source evidence shows (TypeScript on V8 to Rust):

- A large share of the Copilot runtime's startup cost was Node and V8 initialization and JavaScript loading, which disappeared with the runtime. The speedups therefore do not isolate the language ([GitHub](https://github.blog/ai-and-ml/generative-ai/migrating-the-github-copilot-runtime-to-rust-using-copilot/)). For a Java engine the equivalent is JVM startup and heap overhead (reasoning).
- Per-event resources that a GC hides (async handles, copied buffers) became regressions after translation ([GitHub](https://github.blog/ai-and-ml/generative-ai/migrating-the-github-copilot-runtime-to-rust-using-copilot/)). Reasoning: Java code that allocates freely and relies on the collector will surface the same class of problem, and a database that holds caches, page buffers and transaction state in object graphs will have many more such sites.
- Bun replaced manual deferred cleanup with Rust's `Drop` at every call site and reports that this fixed a range of leaks ([Bun](https://bun.com/blog/bun-in-rust)). Reasoning: Java `close()`, try-with-resources and finalizer or cleaner patterns map onto `Drop` only when ownership is clear.

Reasoning, no source (general language knowledge):

- Garbage collection and cyclic object graphs. Java graphs with cycles (parent and child links, listeners, caches that point back at owners) have no direct owned equivalent. Options are index or arena handles, `Rc`/`Weak` (single thread), or `Arc` plus `Mutex` (shared), and each changes the data structure and its locking. This is a redesign, not a translation, and it is the step where an agent without a human-made ownership plan will make inconsistent choices (compare Bun's up-front lifetimes table, [Bun](https://bun.com/blog/bun-in-rust)).
- Reflection and class loading. Anything that discovers classes at run time (service loaders, plugin and function registries, annotation-driven wiring, serialization by reflection) has no mechanical Rust equivalent; it becomes an explicit registry, a macro, or generated code. Test whether the engine uses such mechanisms before estimating effort.
- Exceptions. Java's checked and unchecked exceptions turn into `Result` plumbing everywhere, or into panics, and the choice changes error semantics (rollback, resource release, partial failure). Panics are also where the search excerpt of the code-quality study points ([arXiv 2602.00840, excerpt via search](https://arxiv.org/pdf/2602.00840)).
- Generics. Java generics are erased and rely on boxing and interfaces; Rust generics are monomorphized with trait bounds, so wildcard types, raw types and runtime casts need design decisions.
- Inheritance. Class hierarchies, abstract base classes and `instanceof` dispatch become traits, enums or composition. The Amazon excerpt above names unmapped features as a weak spot for LLMs ([Amazon Science PDF, via search excerpt](https://cdn.amazon.science/0e/ab/c10459dd4013a7c02f09b8c96f3f/scalable-validated-code-translation-of-entire-projects-using-large-language-models.pdf)).
- JIT-dependent performance. Java's JIT can inline virtual calls and remove allocations at run time, so hot paths that were fast in Java can be slower in a literal translation (cloning, bounds checks, dynamic dispatch), and the reverse. Bun's modest 2 to 5% gain ([Bun](https://bun.com/blog/bun-in-rust)) and the `clone()` anecdote above ([X thread excerpt](https://x.com/penberg/status/2030179677705216218)) are the closest evidence. A port needs the same A/B discipline the benchmark campaign already uses.
- Integer semantics. Java defines wrap-around for int and long overflow; Rust panics in debug builds and wraps in release by default, so overflow-sensitive code (hashes, checksums, offsets) needs explicit wrapping or checked operations. SafeTrans found checked arithmetic almost never used ([SafeTrans HTML](https://arxiv.org/html/2505.10708v2)).
- Off-heap memory and unsafe in Java (`sun.misc.Unsafe`, memory-mapped buffers, `MemorySegment`) are where a database engine would need real Rust `unsafe`, so the "near zero unsafe" results above should not be expected.

Ecosystem: what the engine depends on and the Rust counterparts I could verify exist.

From the upstream `engine/pom.xml` on the `main` branch as fetched on 2026-11-07 ([raw pom](https://raw.githubusercontent.com/ArcadeData/arcadedb/main/engine/pom.xml)): the engine module declares Lucene (10.5.2), GraalVM SDK, polyglot and the JS language (25.4.4.1.1), and jvector (4.0.2). It does not declare Netty or Ratis (they may live in other modules, which I did not open), and a comment in it says the JavaCC plugin was removed in favor of ANTLR4. The local fork may differ.

| Java dependency | Rust counterpart verified on crates.io | Version and last update | Caveat |
|---|---|---|---|
| Lucene | [tantivy](https://crates.io/api/v1/crates/tantivy) | 0.27.0, updated 2026-10-17, about 21.8M downloads | Pre-1.0; feature and analyzer parity with Lucene not checked |
| Ratis (Raft) | [openraft](https://crates.io/api/v1/crates/openraft) | stable 0.9.25, newest 0.10.0-alpha.37, updated 2026-10-10 | Pre-1.0; library only, so log storage and network layers are the user's job; not compared with Ratis behavior |
| Netty (event loop, I/O) | [tokio](https://crates.io/api/v1/crates/tokio) | 1.54.1, updated 2026-10-21, about 1.16B downloads | Covers the async runtime role; codecs and HTTP stacks are other crates I did not verify |
| JavaCC (parser generator) | [pest](https://crates.io/api/v1/crates/pest) | 2.9.5, updated 2026-10-26 | Different grammar model; if the engine now uses ANTLR4 as the pom comment says, the relevant counterpart is [antlr4rust](https://crates.io/api/v1/crates/antlr4rust) (0.6.0, updated 2026-09-27, repository under the `antlr4rust` org; I did not verify whether upstream ANTLR endorses it) |
| GraalVM polyglot JS | [boa_engine](https://crates.io/api/v1/crates/boa_engine) | 0.22.0, updated 2026-08-28 | Crate description says it supports only part of the language; there is no counterpart for polyglot host-object interop, which I could not verify one way or the other |
| jvector | none verified | | Not searched |

## 4. Provenance and license risk of a machine-made port of Apache-2.0 code

The ScanCode case.

- AboutCode reports that an agentic LLM system (an OpenCode harness with a plugin) mechanically ported ScanCode Toolkit from Python to Rust, and that the port was presented as an independent rewrite ([AboutCode case study](https://aboutcode.org/blog/agentic-scancode-port-case-study/)).
- Apache-2.0 obligations AboutCode says were broken: the NOTICE file (partly fixed after contact), copyright and license headers (not fixed, stripped from ScanCode and from vendored third-party code), change notes on modified files (not fixed), and use of the ScanCode name (partly fixed) ([AboutCode case study](https://aboutcode.org/blog/agentic-scancode-port-case-study/)). The article states the port was still non-compliant at publication.
- Evidence AboutCode cites against the independent-rewrite claim: same algorithms, code organization and data-driven design; renamed variables and rewritten comments; prompting for originality, which they say yields surface variation, not independence; and features copied from the upstream issue tracker, including outdated ones ([AboutCode case study](https://aboutcode.org/blog/agentic-scancode-port-case-study/)).
- AboutCode's own conclusion is that agents strip attribution by default unless post-processing steps preserve it, and they recommend running compliance tooling and provenance checks on ports ([AboutCode case study](https://aboutcode.org/blog/agentic-scancode-port-case-study/); the same page also names the MatchCode work on cross-language similarity detection). This is one maintainer's account of a dispute, not a court finding.

What the Apache-2.0 text requires of anyone who redistributes the work or derivative works ([license text](https://www.apache.org/licenses/LICENSE-2.0)):

- Give recipients a copy of the license.
- Put a prominent notice on every file you changed.
- Keep the copyright, patent, trademark and attribution notices from the source form in the source form of derivative works.
- Carry the relevant NOTICE content into the derivative work.
- Do not use the licensor's names or marks except to describe origin and reproduce the NOTICE (Section 6).

The license defines derivative works as works based on or derived from the Work, and the page does not say whether a translation into another language counts ([license text](https://www.apache.org/licenses/LICENSE-2.0)). AboutCode treats the ScanCode port as a derivative ([AboutCode case study](https://aboutcode.org/blog/agentic-scancode-port-case-study/)).

Other discussion of AI rewrites and relicensing.

- chardet 7.0.0 (March 2026) was an LLM-driven rewrite relicensed from LGPL to MIT; the original author objected, lawyers disagreed about whether any copyrightable material carried over, the maintainer later moved the code to 0BSD, and no court ruling was found ([Phoronix](https://phoronix.com/news/chardet-llm-rewrite-relicense), [Heather Meeker](https://heathermeeker.com/tag/copyleft/), via search excerpts). The clean-room question (who saw the original code) was the core of the argument in those excerpts.
- The Bun and Copilot ports are same-owner migrations, so they carry no third-party license question ([Bun](https://bun.com/blog/bun-in-rust), [GitHub](https://github.blog/ai-and-ml/generative-ai/migrating-the-github-copilot-runtime-to-rust-using-copilot/)). They say nothing about the case where the porter is not the copyright holder.

What a port must preserve (my synthesis from the sources above, not legal advice):

- Treat a mechanical, test-guided translation of the engine as a derivative work and keep it under Apache-2.0; do not rely on a clean-room claim, since the agent reads the whole source (reasoning, consistent with [AboutCode](https://aboutcode.org/blog/agentic-scancode-port-case-study/)).
- Carry over the LICENSE and the NOTICE content, and re-add the copyright and license header to every generated Rust file that derives from a Java file, because agents drop headers by default ([AboutCode](https://aboutcode.org/blog/agentic-scancode-port-case-study/); requirements from the [license text](https://www.apache.org/licenses/LICENSE-2.0)).
- Mark changed files and keep third-party and vendored notices (AboutCode found these stripped too) ([AboutCode](https://aboutcode.org/blog/agentic-scancode-port-case-study/)).
- Do not name the port after the original unless the owner agrees; the ScanCode dispute included a trademark use ([AboutCode](https://aboutcode.org/blog/agentic-scancode-port-case-study/), [Section 6](https://www.apache.org/licenses/LICENSE-2.0)).
- Keep a provenance record: source commit, prompts or workflow, the agent's commit history. AboutCode used commit history and tracker mining to show derivation ([AboutCode](https://aboutcode.org/blog/agentic-scancode-port-case-study/)). Run a license and copyright scanner over the output as a CI step (AboutCode's own recommendation, same page).
- Do not prompt for "originality" to hide lineage; AboutCode reads that as evidence of derivation, not independence ([AboutCode](https://aboutcode.org/blog/agentic-scancode-port-case-study/)).
- Contact upstream before publishing a port of a project you do not own (AboutCode recommends engaging the upstream community, same page).

## 5. What I could not verify

- No source studies Java (or any other GC object-oriented language) to Rust at repository scale. The 31.5% Java figure is GPT-4, function level, from [RustRepoTrans v1](https://arxiv.org/html/2411.13990v1); v6 reports no per-language breakdown, and the [Lost in Translation](https://arxiv.org/abs/2308.03109) page does not list which language pairs it tested.
- I did not read full papers for ORBIT, RustPrint, PR2, FLOURINE, Lost in Translation or the Future Internet study; for those I read abstract pages (the Future Internet abstract via [Crossref](https://api.crossref.org/works/10.3390/fi18090471), because the [MDPI page](https://www.mdpi.com/1999-5903/18/9/471) returned 403). Models for ORBIT are not named on the abstract page.
- Several numbers come from search-result excerpts only: FLOURINE's 40.3% and 7.0% failure shares, the code-quality study's panic and thread-safety finding (the PDF was unreadable), the Amazon paper's unmapped-feature finding, the SQLite-rewrite latency thread, the chardet and Heather Meeker details, The Register's Bun coverage, and the JVM-to-Rust Medium anecdote.
- Bun test counts and line counts are from the maintainer's own post; secondary coverage conflicts (for example 100% versus 99.8% on one platform, and "a million lines" versus about 780K), so I used the primary post. The model was pre-release and the owner is the model vendor, which may limit how far the result generalizes.
- Crate checks cover existence, latest version and last update from the crates.io API only. I did not check API stability, performance, feature parity with the Java library, or whether the maintainers' own docs call them production ready. The tantivy, tokio and pest pages were long and the tool read the first 100,000 characters only.
- I did not open other ArcadeDB modules, so Netty and Ratis use is unconfirmed, and the engine pom I fetched is upstream `main` at fetch time, not necessarily the local fork or pinned release.
- Not searched: Rust counterparts for jvector, memory-mapped page I/O, and Cypher or SQL parsers beyond pest and antlr4rust; Java-specific crash-safety or durability testing of any port; any study of porting a database engine that uses an independent oracle (only an informal thread was found).
- Legal conclusions are not verified: there is no court ruling in any source I found on whether an LLM translation is a derivative work, and nothing here is legal advice.
