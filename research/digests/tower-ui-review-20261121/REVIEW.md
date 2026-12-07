# Humem Tower visual review, 2026-11-21 (read-only; parent verifies before filing)

Images: /tmp/claude-1000/-home-tk-repos-humemai/118ce1e3-a480-4c96-b742-ce45c80e9cc1/scratchpad/tower_ui_review_20261121/ (full shots `PAGE-WIDTH.png`; readable slices in `crops/PAGE-WIDTH_pN.png`). Tower build seen: 0.3.0.dev0 (b85b6808e6).

## Method and limits

- 7 pages (Overview, Health, History, Inbox, Issues, Queue Jobs tab, job page `/jobs/mini/cand-integration-v4`) at 390, 768, 1280, 1920 px, light. Inbox only at 390 and 1280. I added `/queue?view=scheduled` at 390 and 1280 because the Jobs tab is empty (0 jobs) and nothing else on Queue is a table. The Pulls tab, the Other tab and `/jobs` at 768/1920 were not read (shot or measured only).
- The listed heights cut most pages: Inbox is 18,322 px tall at 390, Issues 16,699 px at 390 and 21,250 px at 1280, Health 9,743 px at 390, Overview 6,055 px at 390. Only the top of each long page was read, plus the slices named above.
- Dark mode: `--blink-settings=preferredColorScheme=1` did NOT work (the shots in `*-dark.png` are light, identical to the light ones; ignore them). I redid dark with Chrome DevTools media emulation (`Emulation.setEmulatedMedia`): `crops/dark2-*`. Read: Overview 390 (p1, p2), Overview 1280 (p2), Health 390 (p2).
- Hard numbers come from a DevTools script (scrollWidth, text under 14 px, tables, computed text contrast) at all four widths: `tower_measure_20261121.out` and `tower_dark_20261121.mjs` output in the scratchpad.
- Measured: no page scrolls sideways at 390, 768, 1280 or 1920 (no element past the viewport outside a table scroller). Every table scroller has `role=region`, `tabindex` and `aria-label`. No text under 14 px except the 12 px "?" hint glyphs (8 to 29 per page). Computed text contrast: 0 text nodes under 4.5:1 in light and dark on Overview, Health (390, 1280) and Issues (dark 1280). Borders, icons and the plots were not measured.

## Findings, most severe first

| # | Page, width | What is wrong | Image | Severity | Proposed fix |
|---|---|---|---|---|---|
| 1 | Overview, Health, History, Issues, Queue Scheduled; 390 (Health, History, Issues, Inbox also 768) | Tables still show only the first two columns on a phone; the answer column is the hidden one (Host lanes State and Cores, Snapshots Age, Versions Version, Memory CPU, Disks Reallocated, History Issue and Time, Issues Updated and Jobs, Scheduled Last result and Next run). 11 of 13 Health tables scroll at 390. A scroll shadow now exists but the answer is still off-screen. | overview-390 (crops p2), health-390 (p1 to p3), history-390 (p1), issues-390 (p1), queue-scheduled-390 (p1) | should fix | Under 600 px render each row as a stacked block (id first, label/value lines, badge beside the title) in the shared table renderer, as the README's "wide tables" rule asks. |
| 2 | Inbox; 390, 1280 | Event text is cut mid-word with no ellipsis ("so t", "is exhau", "the GC fla"); the Ack control sits at a different x in every row (beside the select in some rows, wrapped under the "PR ref or none:reason" input in others). | inbox-390 (p1), inbox-1280 (p1) | should fix | Clamp the event to 3 lines with a word-boundary ellipsis and the full text in `title`; give the Action cell a fixed two-line layout so Ack is always in the same place. |
| 3 | History 390/768/1280, job page 390/1280 | Ids and job titles break after hyphens and inside names (`regression-sweep-` / `964f2838e1-laptop-` / `20261120`; the job Title path breaks `post4-glue-` / `ab-` / `20261115` and leaves "ab-" alone on a line). History also prints the same id twice for the sweep rows (title in mono, then the link). | history-390 (p1), history-768 (p1), job-390 (p1), job-1280 | should fix | `<wbr>` only after `/ . _`, `white-space: nowrap` inside a name, drop the second copy when title equals id (README Data display rule 6). |
| 4 | Issues; 390, 768, 1280, 1920 | The main column is the narrowest: Title is about 230 px (5 to 7 lines at 1280) while Jobs is 230 to 300 px wide and holds a single small dot in all but two rows; at 1280 the table scrolls sideways (Assignees clipped). Assignees repeats "tae898" in every row. The page is 21,250 px tall at 1280 with no paging. | issues-1280 (p1), issues-1920 (p1), issues-768 (p1) | should fix | Jobs `short` (content width), Title takes spare width, hoist Assignees into the "same in every row" line, show "none" not a dot, page or cap the list at about 50 rows with "show more". |
| 5 | Queue Jobs tab; all widths | Empty state says "No job matches these filters." although no filter is active, and an orange notice "The order buttons need an area: choose one in the filter above..." shows with no jobs and no buttons. A non-expert cannot tell whether nothing is queued or something is broken. | queue-390, queue-1280 | should fix | Empty state: "Nothing is queued. Finished jobs are on History." (what it is, then the next step); show the area notice only when order buttons exist. |
| 6 | Queue Scheduled; 1280 (and 390) | Schedule column prints raw systemd syntax (`*-*-* *:00/5:00`, `*:00/15:00, 3min after boot`); Owner reads "timer" in every row, so the column says nothing. At 390 only Timer and Owner are visible and row heights are uneven (hidden Runs text wraps, rows twice their text height). | queue-scheduled-1280 (p1), queue-scheduled-390 (p1) | should fix | Show "every 5 min", "daily 03:30"; show the owner (ours, other area, system) or drop the column; stacked rows on phones (see #1). |
| 7 | Overview, Health; 390 and 1280, light and dark | Temperature plot caption "dashed line: 90 C warning limit" has no degree sign and sits on the dashed line and the data peak, so the text is struck through. | overview-390 (p2), crops/dark2-overview-1280_p2 | should fix | Put the caption above the plot with 4 px clearance, "90 °C" with a non-breaking space. |
| 8 | Overview, Health, Issues, History, Inbox; all widths | Ages mix forms: "80 s ago", "84 s ago", "75 s ago" next to "2 min ago" and "under 1 min ago" (Health Snapshots, Overview Snapshot, Memory Read). The Data display rule is whole minutes below 1 h. | health-1280 (p1), health-1920 (p1), overview-1280 (p1) | nit | One formatter: "under 1 min ago", then whole minutes; absolute time in `title`. |
| 9 | Health Memory; 390, 1280 | At 390 the CPU column and its plot are clipped at the scroller edge ("3.8" cut). At 1280 each row is about 210 px tall with Read, Since and Allowed nearly empty, and the plot is separated from its numbers by a gap. | health-390 (p2), health-1280 (p2) | nit (390 case is #1) | Put the plot beside, not below, the figures at 1280; stacked row on phones. |
| 10 | History; 390, 1280, 1920 | Danger badge "I none" for a job with no issue: red styling for a normal state, and the symbol reads as the letter I (also "I 1 failed systemd unit"). "gone", "noticed" and "From gone" on a finished job are unexplained jargon except in the header "?". | history-1280 (p1), overview-390 (p2) | nit | Quiet outline badge "none"; use a clear symbol for danger; one plain sentence under the table saying what "gone" and "noticed" mean. |
| 11 | Overview; 390, 1280 | Wording for a non-expert: "Feed: The collect and push tasks of the Worker run beside the old units and write a copy that the Tower does not read yet", "Laptop service: Upstream watcher (?)". | overview-390 (p1), overview-1280 (p1) | nit | One short sentence per row, say what it means for the owner ("laptop pushes to the Tower: off, not used yet"). |
| 12 | Health, Job, Overview; 1280, 1920 | Narrow tables ("Last deploys", job "State changes", "Host conditions") sit inside a full-width bordered frame, leaving an empty bordered area to the right; at 1920 Overview uses a 1600 px frame and Health, History, Issues 1728 px (`tw-wide` missing on Overview), so the brand and nav jump 64 px between pages. | health-1280 (p2), job-1280, overview-1920 vs health-1920 | nit | Shrink the frame with the table (`width: fit-content` on the wrapper); add `tw-wide` to Overview or give every page the same frame. |

More nits (not in the top 12): muted 14 px paragraphs have about 28 px line spacing (roughly double) against body text (History intro, Queue Scheduled intro, Tower DB, Versions notes) so the page looks unevenly spaced; Inbox placeholder clipped at 390 ("PR ref or non"); the 12 px "?" glyphs are below the 14 px floor (labels only is allowed for `--hm-text-xs`, a glyph is borderline); 3 of 6 standalone controls measured under 44 px at 390 on Overview (nav items look about 30 px tall; hints keep a 44 px hit area by design, so check nav only); ellipsis in History titles cuts mid-word ("overla...", "tie...") instead of at a word.

## Status of the 2026-11-16 defects (U1 to U25)

- U1 phone tables hide the answer column: STILL THERE (a scroll shadow was added, no stacked layout). Same severity.
- U2 Queue table, "Waits for" clipped, row heights: CANNOT VERIFY (Jobs tab is empty, 0 jobs). The Scheduled table has the same uneven row heights at 390: still there.
- U3 History failure text, full paths: FIXED (two lines, `~/.../ab-score.md` cut in the middle).
- U4 Issues Title narrowest, Item breaks mid-name: PARTLY (Item no longer breaks; Title still narrowest, Jobs still wide and empty).
- U5 Pulls tab: NOT CHECKED.
- U6 titles cut with no ellipsis: PARTLY (History now has an ellipsis but cuts mid-word; Inbox events still cut with no ellipsis).
- U7 "Why they wait" run-on: CANNOT VERIFY (no Next up block, queue empty).
- U8 six-line note in a value column: FIXED (note spans the card under the list).
- U9 "cores 14,15, 10 GiB": FIXED (cores and cap on separate lines in the Memory table).
- U10 queue filters (Area alone, 800 px on phones): FIXED (details "Filters (none active)" on phones, tidy grid at 1280).
- U11 note far from the Since field: FIXED (helper under the input).
- U12 two equal tab rows: IMPROVED (shorter labels, second row smaller), still two rows.
- U13 Database card half width, path breaks "controlplane.d/b": FIXED.
- U14 two-column tables stretched: FIXED for width, new cosmetic frame gap (#12).
- U15 left-aligned numbers, Age units mixed: PARTLY (numbers now right-aligned mono; Age still mixed, #8).
- U16 card titles, status as plain text: FIXED (status is a badge).
- U17 "98 C" without degree sign: STILL THERE in the plot caption ("90 C"); values elsewhere show "51 °C".
- U18 nav wraps to two rows at 390: FIXED (one row).
- U19 sort note order: FIXED (as far as seen on Overview).
- U20 "Queue order" sub-heading: CANNOT VERIFY.
- U22, U23 Other and Issues rows repeat constants: PARTLY (Issues hoists "no job in 209 of 211 rows"; Assignees still repeats). Other tab NOT CHECKED.
- U24 Inbox empty text: NOT APPLICABLE (Inbox has 79 unacknowledged events now).
- U25 clipped placeholders: PARTLY (fits on filters at 1280; still clipped in Inbox at 390).
- Plots in the wrong column and caption overflow at 390 (from the brief): plots now sit in their own value column on Overview and Health (fixed); the temperature caption collides with its dashed line (#7).

## What looks good

No sideways page scroll anywhere, scrollers are named and focusable, text contrast passes in both themes, dark mode renders cleanly (cards, badges, plots, tables), host cards share one height at 1280 and 1920, prose stays at the measure, page frame is capped and centred, the nav fits one row at 390, filters collapse on phones, and the Tower DB card, status badge and "Last deploys" table are tidy.
