# `.notes` triage: the five humemai research repositories

Date of scan: 2026-11-10. Read-only. Sizes from `du` (human-readable, so rounded), counts from `git`, dates from `find -printf` and `git log`. Class sums in the summary are my arithmetic over the du figures (approximate, "~"). Nothing was read from data files; the only files read were small markdown, readme, checklist and README texts (reviews and rebuttals read at most the first lines to classify).

## Summary

What the weight is: in all five, the `.notes/` is a paper archive (`papers/<venue>-2026/`), not a run-output store. There is no benchmark campaign output here. The heavy items are (1) screen and audio recordings of one conference talk (co-learning), (2) a Python virtualenv and a git checkout nested inside a slides folder (roomkg-meta-policies), (3) paper figure PDFs and rendered graph PDFs (roomkg-baselines, roomkg-meta-policies), (4) git history (`.git` is 687 MB of the 1.4 GB in co-learning because the video blobs were committed).

| notes dir | total | `.git` | working tree | active? | recommendation |
|---|---|---|---|---|---|
| co-learning | 1.4G | 687M (121 loose objects + 546 MiB pack, 4 commits) | 701M | paper published (RO-MAN, arXiv v3 announcement pending); parent last commit 2026-10-19; issues disabled | THIN IT |
| roomkg-baselines | 314M | 197M (129 commits, loose objects, size-pack 0) | 117M | NAI journal resubmission 2026-08-17, decision pending; parent last commit 2026-10-19; no open issues | LEAVE until the NAI decision, then thin the duplicates |
| roomkg-meta-policies | 377M | 59M (34 commits, loose) | 318M | ISWC paper published (LNCS 17126); arXiv v5 announcement pending; parent last commit 2026-10-19; no open issues | THIN IT (142M virtualenv) |
| kg-memory-transfer | 39M | 12M (12 commits, loose) | 27M | RLJ paper published; journal-ref open; parent last commit 2026-10-19; no open issues | LEAVE |
| scipy_proceedings | 1.0M | 380K (4 commits) | 0.6M | paper published 2026-10-06; arXiv draft submitted 2026-11-05, ID pending; parent (public fork) last commit 2026-10-06; issues disabled | LEAVE (nothing worth the effort; fold the arXiv step into the tower) |

Sizes by class, working tree only, approximate (sum of the rows below):

| class | co-learning | roomkg-baselines | roomkg-meta-policies | kg-memory-transfer | scipy_proceedings |
|---|---|---|---|---|---|
| KEEP-PRIVATE | ~0.2M | ~8M | ~12M | ~2M | ~0.1M |
| RESULTS-DATA | ~47M | ~65M | ~57M | ~25M | 0 |
| TO-REPO | ~10M | 0 | 0 | ~0.04M (3 analysis scripts, unclear) | 0 |
| STALE (delete candidate) | ~647M | ~12M | ~174M | 0 | ~0.5M |
| UNCLEAR | 0 | ~34M | 0 | 0 | 0 |
| TO-ISSUE | 0 | 0 | 0 | 0 | 0 |
| TO-TOWER (text only, a few KB) | README status lines | README status lines | README status lines | README open item | arxiv-2026 log |

No item qualifies as TO-ISSUE. Everything is either paper-private (reviews, rebuttals, cover letters, copyright and payment records, arXiv licence decisions) or paper material whose public form already exists (arXiv, the parent repo, the proceedings). Nothing here is a maintainer-facing decision that belongs on a GitHub issue.

### The five most valuable moves

1. co-learning: the raw talk recordings are 642M of the 701M working tree (`talk/out/talk-20260918-171340.mkv` 582,020,023 bytes, `-raw.mp4` 58M, `-raw.mp3` 24M). The converted `-final.mp4` (41M) and the submitted `final-submission.mp4` (3.5M) supersede them (talk README: `record.sh finish` converts the newest take; the upload deadline was 2026-09-25). Deleting the working-tree files frees 642M. It does NOT shrink the notes `.git` (687M), because all five video files are committed blobs; that needs a history rewrite of a 4-commit local-only repo, which is his call. The mini snapshots keep the files for up to 14 days after deletion.
2. co-learning: the PUBLIC parent README links to `./paper`, `./paper/roman-2026` and `./paper/supplementary-material`, and none of these exist in the working tree or in `origin/main` (checked with `git ls-tree origin/main`; the notes commit `edbde1e` says the paper materials were "moved out of the public co-learning repo"). The three links are broken on GitHub today. Either restore `paper/supplementary-material` (2.2M, already public earlier and promised by the README) and the camera-ready source into the parent, or edit the README. It is the only item in the five that is a user-facing defect.
3. roomkg-meta-policies: `papers/iswc-2026/slides/.venv` is 142M and regenerable (`uv.lock` and `pyproject.toml` are present; `uv sync` recreates it). The slides folder is also a git checkout of the private GitHub repo `tae898/iswc-2026-slides` (13 commits, `main...origin/main`, clean, last push 2026-10-28), so its 76M `.git` is redundant with GitHub. Consider moving that checkout out of the notes (for example next to the other tae898 repos) so the notes carry no virtualenv.
4. roomkg-baselines: proven duplicates (cmp or diff -rq): `ns-ai-2026/data/memory_state_graphs` equals `papers/data/memory_state_graphs` (6.9M); `attic-from-roomkg-baselines-git-history/data/memory-{kg,tkg}.yaml` (5.2M) are byte-identical to `ns-ai-2026/data/memory-{kg,tkg}.yaml`; `env-analysis.pdf` exists three times (377,369 bytes each). Also: the three small notes `.git` dirs of this repo family (roomkg-baselines 197M, roomkg-meta-policies 59M, kg-memory-transfer 12M) report `size-pack: 0 bytes`, i.e. all loose objects; a plain `git gc` in each notes repo would pack and delta them. That is non-destructive and likely cuts them a lot (not measured; I ran nothing that writes).
5. Fold the "pending" status lines into the control plane: co-learning arXiv v3 announcement (submit/8300917), ISWC arXiv v5 announcement (submit/8300962), SciPy arXiv ID (draft 8334537, then update humem.ai research page, news post, taewoon.kim post), RLJ journal-ref (when the volume is listed), NAI decision. After that, each README's "arXiv status" block is history.

### Risks and things that must stay private

- Personal or financial: `co-learning/.notes/papers/roman-2026/payment/` (registration, payment confirmations, a bank-app receipt; the notes README itself says "contain personal data"); `roomkg-meta-policies/.notes/papers/iswc-2026/copyright-form-signed.pdf` (4.4M, signature) and `89_authorRegistration.pdf` (address).
- Licence and rights decisions (accepted-risk notes about arXiv versions under CC BY versus the publisher licence, copyright-transfer ids): `co-learning/.notes/papers/roman-2026/README.md`, `roomkg-meta-policies/.notes/papers/iswc-2026/README.md` and `camera-ready-submission-checklist.md`. Never post publisher PDFs; the ISWC README says the Version of Record is under exclusive licence.
- Reviews, rebuttals, cover letters, editor correspondence: co-learning `reviews.md`; roomkg-baselines `ns-ai-2026/{reviews-round1.md,response-to-reviewers.*,cover-letter.txt,correspondence-page-length.md,revision-progress.md}` and `eswc-2026/rebuttal.md`; roomkg-meta-policies `kr-2026/review-rebuttal.md`; kg-memory-transfer `rlc-2026/reviews-and-rebuttal.md`. Live decision (NAI) is still pending.
- `roomkg-meta-policies/.notes/papers/iswc-2026/promotion.md` (draft social posts) is drafted personal voice, already published per its own text; low risk, still private.
- Nothing that looks like a credential was found by name (no `.env`, token, key or `secrets` files in the five). I did not scan file contents for secrets beyond the listed small texts.

## 1. co-learning/.notes (1.4G; 4 commits; newest 2026-11-02 "RO-MAN 2026: README, arXiv update bundle (2026-10-30), talk materials, updated final-submission video"; parent `humemai/co-learning` last commit 2026-10-19, issues disabled)

Parent relation: the parent is the public code and data repo (analysis, data, figures, runtime). The notes hold the paper (not in the parent), supplement, talk and submission records. Paper: RO-MAN 2026 paper 104, arXiv 2606.18836, IEEE Xplore added 2026-10-08. Nothing here is regenerable by script (recordings), but only the final video is needed.

`.git` 687M: five video blobs committed (582,020,023 + 60,601,699 + 42,516,911 + 24,859,488 + 3,601,471 bytes by `cat-file --batch-check`).

| item | size | newest mtime | class | evidence / proposal |
|---|---|---|---|---|
| `papers/roman-2026/README.md` | 2K | 2026-10-30 | KEEP-PRIVATE + TO-TOWER | licence and copyright ids, arXiv version decisions and accepted risks. The status block (v3 submitted, announcement pending) is tower material; the rest stays. |
| `papers/roman-2026/reviews.md` | 14K | 2026-06-02 | KEEP-PRIVATE | associate editor and reviewer comments. |
| `papers/roman-2026/cfp.md` | 9K | 2026-06-02 | STALE | public call for papers; re-downloadable. Delete candidate (trivial size). |
| `papers/roman-2026/payment/` | 95K | 2026-06-17 | KEEP-PRIVATE | payment and registration confirmations (personal and financial). Never in a public place. |
| `papers/roman-2026/arxiv-update-2026-10-30.{zip,pdf}` | 1.3M + 1.2M | 2026-10-30 | RESULTS-DATA | exactly what was submitted as arXiv v3 (submit/8300917). Keep until arXiv shows v3. |
| `papers/roman-2026/arxiv-update.zip` | 1.3M | 2026-07-28 | STALE | source of arXiv v2; v3 supersedes it. Delete candidate. |
| `papers/roman-2026/main.tex`, `references.bib`, `ieeeconf.cls`, `main.pdf`, `figures/` | 44K, 27K, 202K, 1.2M, 1.9M | 2026-07-28 (figures 2026-06-02) | TO-REPO (needs one decision) | camera-ready source, already public as arXiv source. The public README claims `paper/roman-2026/` holds exactly this. One question: may the camera-ready PDF and source go back into the parent (IEEE notice and copyright line), or should the README link to arXiv only? |
| `papers/roman-2026/main.{aux,bbl,blg,fdb_latexmk,fls,log,out}` | ~0.1M | 2026-07-28 | STALE | LaTeX build artifacts, regenerable. Delete candidates. |
| `papers/roman-2026/final-submission.mp4`, `video_*_ieee_xplore.txt` | 3.5M, 1.3K | 2026-09-18, 2026-06-17 | RESULTS-DATA | the submitted demo video and its Xplore text. Keep (not regenerable without MATRX). |
| `papers/roman-2026/talk/final-submission.mp4` | 3.5M | 2026-09-18 | STALE | byte-size equal copy of the file above, kept only so `file://` loading works (talk README). Delete candidate, or keep as it is tiny. |
| `papers/roman-2026/talk/RO-MAN2026_104_presentation_20260918-171340-final.mp4` | 41M | 2026-09-18 | RESULTS-DATA | the converted talk video for the no-show remedy (upload deadline was 2026-09-25). Keep one copy. Question: confirm it is the file that was uploaded. |
| `papers/roman-2026/talk/out/talk-20260918-171340.mkv` | 560M (582,020,023 bytes) | 2026-09-18 | STALE | raw screen+webcam take; `record.sh finish` produced the `-final.mp4` from it. Delete candidate. Checked: `-final.mp4` exists, deadline passed. |
| `papers/roman-2026/talk/...-raw.mp4`, `...-raw.mp3` | 58M, 24M | 2026-09-18 | STALE | raw intermediate takes superseded by `-final.mp4`. Delete candidates. |
| `papers/roman-2026/talk/{deck.html,build.py,record.sh,README.md,img/,RO-MAN2026_104_slides.pdf}`, `talk/out/slide-*.png`, `contact.png`, `expected.png`, `o.png`, `s.png` | ~7M | 2026-10-19 | TO-REPO (low priority) | talk deck source, render and recording scripts. The scripts are reusable for other talks (build.py points at `stateloop/decks/.venv`); slides PDF is public-safe. The 4 loose PNGs (`contact`, `expected`, `o`, `s`, 2026-09-18) look like layout checks: STALE. |
| `papers/roman-2026/figures/` | 1.9M | 2026-06-02 | RESULTS-DATA | paper figures, 36 files incl. CP graph images. Duplicates of parent figures and `talk/img` partly. Keep. |
| `papers/supplementary-material/` | 2.2M | 2026-06-02 | TO-REPO | markdown, figures, PDF. The public README says this lives in `paper/supplementary-material/`, but it is not there. Move back to the parent (it was public before) or drop the README links. |

Recommendation for co-learning: THIN IT. Stays in notes: README, reviews, payment, arXiv v3 bundle, final talk video, final-submission video, deck and scripts (or move scripts out), camera-ready source (until the README decision). Delete candidates: raw takes (642M), arxiv-update.zip, build artifacts, cfp, duplicate video. Net working tree goes from 701M to about 55M. The 687M `.git` only shrinks with a history rewrite (his word) or by retiring the whole notes repo to the mini cold storage after the paper is announced.

## 2. roomkg-baselines/.notes (314M; 129 commits; newest 2026-08-17 "ns-ai: drop the check count from the cover letter"; parent `humemai/roomkg-baselines` last commit 2026-10-19, no open issues)

Parent relation: public code (`agent/`, `run-*.py`, `verify_claims.py`, `results/*.tar.gz`, `figures/`, `examples/memory-snapshots`). Papers: ESWC 2026 submission (arXiv 2408.05861 is the paper), Neurosymbolic AI journal (NAI, `ns-ai-2026`) major revision resubmitted 2026-08-17 (decision not recorded in the notes; the revision log says all later work was cancelled on 2026-07-21). Per-seed results live in the PARENT (`results/roomkg-per-seed-results-*.tar.gz`), so the notes hold figures and episode renders, not the campaign evidence. The notes `.git` is 197M, all loose objects (`size-pack: 0 bytes`).

| item | size | newest mtime | class | evidence / proposal |
|---|---|---|---|---|
| `papers/ns-ai-2026/` (non-data part) | ~5M | 2026-08-17 | KEEP-PRIVATE | NAI revision: `reviews-round1.md`, `response-to-reviewers.{tex,pdf}`, `cover-letter.txt`, `correspondence-page-length.md` (editor email thread), `revision-progress.md`, `cfp.md`, `main.tex`, `main-diff.*`, `submitted-966-1995.tex`, resubmission zips. Live (decision pending). Signal: reviews, rebuttal, editor emails, journal tracking number. |
| `papers/ns-ai-2026/build-all.py`, `build-diff.py`, `build-overleaf.py` | 17K | 2026-08-17 | KEEP-PRIVATE | build scripts for the resubmission bundles; only meaningful with the private zips. Not worth moving. |
| `papers/ns-ai-2026/data/` | 16M | 2026-06-02 | RESULTS-DATA | agent memory yaml (`memory-kg`, `memory-tkg`, ...) and `memory_state_graphs/` (6.9M) from the one traced episode the paper describes. Regenerable only by replaying, and the revision notes say state figures must come from the recorded trace, "never from a fresh replay": keep. |
| `papers/ns-ai-2026/data/memory_state_graphs/` | 6.9M | 2026-06-02 | STALE | identical to `papers/data/memory_state_graphs/` (`diff -rq` shows no difference). Delete candidate: keep one copy. |
| `papers/ns-ai-2026/figures/`, `env-analysis.pdf`, `__pycache__/` | 392K, 377K, 16K | 2026-08-14 | RESULTS-DATA, STALE, STALE | figures keep; `env-analysis.pdf` is a duplicate (same size as two other copies); `__pycache__` regenerable. |
| `papers/eswc-2026/` | 1.7M | 2026-07-28 | KEEP-PRIVATE | ESWC 2026 submission: `rebuttal.md`, `main.tex`, LNCS template (`llncs.cls`, `splncs04.bst`, `readme.txt`, `history.txt` are Springer's public template files: STALE). |
| `papers/arxiv-2026/` | 1.1M | 2026-07-28 | KEEP-PRIVATE | arXiv version source and PDF (paper is public on arXiv; the source copy is a record). |
| `papers/data/` | 16M | 2026-06-02 | RESULTS-DATA | `memory-{lstm,transformer,rdf,rdf-star}.yaml` (4 files, 0.8 to 4.6 MB), `coverage_metrics.md`, `qa-accuracy-all.md`, three `memory_state_*.pdf`, `memory_state_graphs/`. Per-episode traces; keep. Not regenerable without a replay of the same seed and checkpoint. |
| `papers/figures/pdf` (16 files), `papers/figures/png` (10 files) | 30M + 10M | 2026-06-02 | RESULTS-DATA | rendered paper figures (largest 7.7M graph-view PDF). Regenerable from `plot-*.py` in the parent plus `papers/data`; keep because the NAI figure treatment (fonts, no titles, gs-cropped) is a documented multi-step process. |
| `papers/attic-from-roomkg-baselines-git-history/data/` | 5.2M | 2026-07-19 | STALE | `memory-kg.yaml`, `memory-tkg.yaml` byte-identical (`cmp`) to `ns-ai-2026/data/`. Delete candidate. |
| `papers/attic-from-roomkg-baselines-git-history/supplementary-material/` | 34M | 2026-07-19 | UNCLEAR | older supplement of the public repo rescued by commit `ec20385` ("existed only in roomkg-baselines git history"; a search of the parent's 46 commits finds no `memory-tkg.yaml`, so the notes may hold the only copy). Its `memory_state_graphs` differ from the renovated ones (older render), while its `hidden_state_graphs` (10M) are byte-identical to `roomkg-meta-policies/.notes/papers/data/hidden_state_graphs`. One question: is the pre-2026-07-21 supplement (notebook `env-analysis.ipynb`, `bird-eye-view.pdf`, `knowledge-graph-view.pdf` 7.7M) worth keeping as history, or is the revised `ns-ai-2026/supplementary.zip` (906K) the only supplement that counts? |
| `papers/attic-from-roomkg-baselines-git-history/env-analysis.pdf` | 377K | 2026-04-09 | STALE | duplicate. |
| `texput.log` | 751 B | 2026-08-14 | STALE | stray TeX log in the notes root (`*.log` is git-ignored). |

Recommendation for roomkg-baselines: LEAVE until the NAI decision (live revision). Afterwards thin only the proven duplicates (about 12M) and run `git gc` on the notes repo; ask the attic question. No data here to archive elsewhere: the campaign data is in the public parent.

## 3. roomkg-meta-policies/.notes (377M; 34 commits; newest 2026-11-02 "ISWC 2026: camera-ready files, arXiv v5 upload, corrected source, checklist and promotion edits"; parent `humemai/roomkg-meta-policies` last commit 2026-10-19, no open issues)

Parent relation: public code and `supplementary-material/` (6.4M, current). Papers: ISWC 2026 (published, LNCS 17126, arXiv 2607.18368) and an earlier KR 2026 submission (reviews say the paper "is not reviewable" in the first lines of the first review; outcome otherwise not recorded). `.gitignore` excludes `papers/iswc-2026/slides/` from the notes git, so the 259M slides folder is covered only by the mini file backup and its own GitHub remote.

| item | size | newest mtime | class | evidence / proposal |
|---|---|---|---|---|
| `figure-renovation-plan.md` | 5K | 2026-07-23 | STALE | header: "STATUS 2026-07-22: COMPLETE". Superseded by the done work. It holds one reusable idea (regenerate state figures from the recorded trace, never a fresh replay), already recorded in the roomkg-baselines revision notes. One question: follow-up (1) says to tag `v0.1.1` because content changed after `v0.1.0`; the remote has only `v0.1.0` (`git ls-remote --tags`), the published paper cites v0.1.0, and `git diff --stat v0.1.0 HEAD` shows 112 files changed. Is that follow-up now moot? |
| `papers/iswc-2026/README.md`, `camera-ready-submission-checklist.md` | 2K, 5K | 2026-10-30, 2026-10-03 | KEEP-PRIVATE + TO-TOWER | licence clauses, copyright decisions, deadlines; accepted-risk notes. arXiv v5 pending line is tower material. |
| `papers/iswc-2026/copyright-form-signed.pdf`, `89_authorRegistration.pdf` | 4.4M, 52K | 2026-07-25, 2026-08-06 | KEEP-PRIVATE | signed form (signature) and registration proof (address). Never public. |
| `papers/iswc-2026/promotion.md` | 2K | 2026-10-19 | KEEP-PRIVATE | draft LinkedIn and X text; posts are already live per the file. Low value, tiny. |
| `papers/iswc-2026/cfp.md` | 69K | 2026-06-02 | STALE | public CFP. |
| `papers/iswc-2026/iswc2026-paper89-camera-ready.{pdf,zip}`, `corrected-source-2026-10-03.zip`, `arxiv-upload.zip`, `arxiv-upload-v5-2026-10-30.{zip,pdf}` | ~2.3M total | 2026-08-06 to 2026-10-30 | RESULTS-DATA | the exact submitted bundles, in order (v3, v4 base, v5). Keep the v5 pair and the camera-ready; the older zips are intermediate (STALE once arXiv shows v5, delete candidates, 0.6M). |
| `papers/iswc-2026/supplementary-material/` (dir) and `supplementary-material.zip` | 7.5M + 6.7M | 2026-05-05, 2026-06-02 | STALE | older copy of the supplement. The parent `supplementary-material/` (6.4M) is the current one (its README differs at byte 94: the parent's is newer). Delete candidates. |
| `papers/iswc-2026/springer-lncs-template/` | 1.9M | 2026-07-28 | STALE | Springer's public template. Delete candidate. |
| `papers/iswc-2026/slides/.venv/` | 142M | 2026-10-09 | STALE | virtualenv; `uv.lock` and `pyproject.toml` present. Regenerable by `uv sync`. Delete candidate. |
| `papers/iswc-2026/slides/.git/` | 76M | 2026-11-02 | STALE (redundant) | checkout of private GitHub repo `tae898/iswc-2026-slides` (13 commits, clean, `main...origin/main`, `pushedAt` 2026-10-28). Everything in it is on GitHub. Consider relocating the checkout out of the notes rather than deleting it. |
| `papers/iswc-2026/slides/data/` | 35M | 2026-10-27 | RESULTS-DATA | slide figure data (`figures` 29M, `agent_memory` 4.7M, `hidden_state` 0.8M): inputs to the deck; committed to the slides repo. |
| `papers/iswc-2026/slides/{deck.html,render.py,img/,paper/,brand/,fonts/,*.pdf}` | ~8M | 2026-10-19 | TO-REPO (low priority) | talk deck and render scripts; already in the private slides repo. |
| `papers/data/` | 22M | 2026-06-02 | RESULTS-DATA | Q-value traces (`q_values.yaml` 35K, `states_q_values_actions_test.yaml` 4.6M), `results.md`, `train.yaml`, `memory_state_graphs/` 6.9M and `hidden_state_graphs/` 10M. Its `hidden_state_graphs/` (10M) is byte-identical (`diff -rq`, no output) to `roomkg-baselines/.notes/papers/attic-from-roomkg-baselines-git-history/supplementary-material/hidden_state_graphs`, so that 10M exists twice across the two notes. Its `memory_state_graphs/` differs from the roomkg-baselines copy (different episode renders). Keep this one. |
| `papers/kr-2026/review-rebuttal.md` | 26K | 2026-06-02 | KEEP-PRIVATE | KR 2026 reviews and rebuttal. |
| `papers/kr-2026/supplementary-material.zip` | 15.5M | 2026-06-02 | STALE (not proven) | 305 files (16,874,151 bytes uncompressed) versus the ISWC zip with 147 files, so it is not a copy; it is the KR-era supplement. Probably superseded by the parent's supplement. Delete candidate after one question: is KR 2026 over (rejected or withdrawn)? |
| `papers/kr-2026/{main.tex,main.pdf,references.bib,kr.sty,kr.bst,cfp.md,figures/}` and build files | ~1M | 2026-07-28 | KEEP-PRIVATE / STALE | KR submission text; template files and `cfp.md` are STALE, build artifacts STALE. |

Recommendation for roomkg-meta-policies: THIN IT. Remove `slides/.venv` (142M) and decide whether the slides checkout lives here; remove the old supplement and template (about 11M); after the KR question, the KR zip (15.5M). Working tree goes from 318M to roughly 60M (or to about 150M if the slides checkout stays). Run `git gc`.

## 4. kg-memory-transfer/.notes (39M; 12 commits; newest 2026-11-02 "RLC 2026: poster edits, README, slides"; parent `humemai/kg-memory-transfer` last commit 2026-10-19, no open issues)

Parent relation: public code (`agent/`, `run-*.py`, `plot-results.py`, `figures/`). Paper: RLJ (RLC 2026), arXiv 2605.22142; v4 equals camera-ready. Open item: set the arXiv journal-ref once rlj.org lists the volume.

| item | size | newest mtime | class | evidence / proposal |
|---|---|---|---|---|
| `papers/rlc-2026/README.md` | 1.2K | 2026-10-30 | KEEP-PRIVATE + TO-TOWER | file map and arXiv status; the open journal-ref item is tower material. |
| `papers/rlc-2026/reviews-and-rebuttal.md`, `cfp.md` | 13K, 14K | 2026-06-02 | KEEP-PRIVATE, STALE | OpenReview reviews and rebuttal; the CFP is public. |
| `papers/rlc-2026/main.{tex,pdf,bib,bbl}`, `rlj.{sty,bst}`, `arxiv-resubmission.zip`, `figures/` | ~1.5M | 2026-07-28 | RESULTS-DATA | camera-ready record and the exact arXiv v4 bundle. Keep. |
| `papers/rlc-2026/poster/`, `slides/`, `poster.log` | 0.7M | 2026-10-19 | RESULTS-DATA | poster and talk sources (poster.tex, slides.tex, PDFs). `poster.log` is STALE. |
| `papers/rlc-2026/main.{aux,blg,fdb_latexmk,fls,log,out}` | ~0.1M | 2026-07-28 | STALE | build artifacts. |
| `papers/data/2026-03-03 16:49:47.220538/` | 19M | 2026-06-02 | RESULTS-DATA | one training run: `q_values.yaml` (16,399,596 bytes), `results.yaml`, `states_q_values_actions_test.yaml`, `plot.pdf`. Not regenerable without retraining (no seed list checked). Keep. |
| `papers/data/2026-03-03 16:49:47.220538__test__large-02-q/` | 2.2M | 2026-06-02 | RESULTS-DATA | test-time outputs of that run, incl. `remember_report` files. |
| `papers/data/memory_state_graphs/` | 3.9M | 2026-06-02 | RESULTS-DATA | rendered memory graphs (PDFs). |
| `papers/data/results-128.md`, `results-256.md` | 5.6K, 6.7K | 2026-06-02 | RESULTS-DATA | score tables by memory capacity (the paper's numbers). |
| `papers/data/{analyze_gating_hypotheses,analyze_remember_actions,plot_remember_actions}.py` | 24K | 2026-06-02 | UNCLEAR | three analysis scripts. Not referenced by the parent README or scripts, and `main.tex` has 0 mentions of "gating" and 1 of "remember". One question: were these analyses cut from the paper, and should the scripts go to the parent repo (TO-REPO) so the 2.2M `remember_report` outputs are reproducible? |

Recommendation for kg-memory-transfer: LEAVE (39M, nothing large, nothing duplicated). Optionally run `git gc` (12M of loose objects) and answer the one question about the three scripts.

## 5. scipy_proceedings/.notes (1.0M; 4 commits; newest 2026-11-05 "arXiv: log the submission"; parent `humemai/scipy_proceedings` is the public fork of `scipy-conference/scipy_proceedings`, last commit 2026-10-06 by the upstream editor, issues disabled)

Parent relation: the paper itself lives in the public fork (`papers/taewoon_kim/`, merged upstream 2026-10-06 as PR #1256) and in the proceedings (DOI 10.25080/fwvt2525). The notes hold working documents that were "NOT committed". The paper is published, so decisions, venue constraints and review material from the proceedings review are history; the proceedings review itself is public on GitHub (PR #1256), so nothing in the unpublished sense. Still, those working documents contain claim-to-evidence mapping for numbers in a published paper.

| item | size | newest mtime | class | evidence / proposal |
|---|---|---|---|---|
| `papers/arxiv-2026/README.md` | 1.7K | 2026-11-05 | KEEP-PRIVATE + TO-TOWER | arXiv plan and log: draft 8334537 submitted 2026-11-05 22:04 KST, ID mail pending; then update humem.ai research page, news post and the taewoon.kim post. Live, tower material until the ID arrives. |
| `papers/arxiv-2026/published/scipy-fwvt2525.pdf` | 550K | 2026-11-05 | STALE (after arXiv is live) | copy of the public proceedings PDF (12 pages, sha256 recorded in the README). Re-downloadable; keep until the arXiv upload is verified. |
| `papers/taewoon_kim/EVIDENCE.md` | 14K | 2026-06-20 | KEEP-PRIVATE | claim-to-source map for the paper's benchmark numbers (names the machines and re-run decisions). Valuable if a reader challenges a number; tiny. |
| `papers/taewoon_kim/PLAN.md`, `REQUIREMENTS.md`, `LITERATURE.md` | 12K, 5K, 10K | 2026-06-18 to 2026-06-20 | STALE | scoping, venue rules and similar-paper review for a paper that is now published. Delete candidates; harmless to keep. |
| `papers/taewoon_kim/TODO.md` | 7K | 2026-10-07 | STALE | its own header says "STATUS: MERGED (2026-10-06)" and "items below are historical". Delete candidate. |
| `posters/taewoon_kim/POSTER.md` | 3.7K | 2026-06-28 | STALE | status still says "NOT YET SUBMITTED" with a 2026-06-29 deadline; the virtual session was 2026-07-15. Whether the poster was submitted is not recorded here: one question if the poster matters, otherwise a delete candidate. |

Recommendation for scipy_proceedings: LEAVE. Total 1.0M; archiving buys nothing. When the arXiv ID arrives, record it in the tower and the humem.ai pages, then the arXiv README and the published PDF copy become delete candidates.

## What was not done

No file inside any `.notes/` or repository was changed, moved, committed or deleted. No `git gc`, no network write. Network reads: `gh issue list` (one per GitHub parent; all returned "no open issues" or "issues disabled"), `gh repo view tae898/iswc-2026-slides`, and `git ls-remote --tags` for roomkg-meta-policies. Result files (.yaml, .json, .mp4, .mkv) were listed only, never opened.
