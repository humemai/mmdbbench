# Humem Tower UI review (18 shots, 1300 and 390 wide)

No page scrolls sideways at 390 and no font is under 14 px. Ranked within each page; severity in brackets.

## All table pages, phone
**U1 (Queue, History, Issues, Pulls, Other, Health, Overview Running now and Resources; 390; high).** Tables show only the first two columns and are clipped at the edge with no scroll cue. State, Issue, Waits for, To, Jobs, "Compared with the Tower" and Total are off-screen: the answer column is the hidden one. Fix: under 600 px render each row as a stacked block (id/title first, then label/value lines, state badge beside the title) in the shared table renderer.

## Queue
**U2 (1300; high).** Table is wider than the window; "Waits for" is clipped, so a pending job's reason is unreadable. Started and Ended both print "not started", Job is squeezed to 5 to 6 lines, row 3 is twice as tall as its text. Fix: merge Started and Ended into one Time column; give Waits for the `long` role.
**U10 (390 and 1300; medium).** Seven filters leave "Area" alone on a second row at 1300; at 390 they take about 800 px before any data. Fix: equal-track grid; on phones a `<details>` "Filters" listing the active ones.
**U9 (also Overview, Job; low).** "cores 14,15, 10 GiB" runs two facts together and wraps as "14,15, / 4 / GiB". Fix: "cores 14, 15 · 10 GiB", non-breaking space before the unit.
**U11 (low).** The note "The Since filter hides old jobs..." sits under the table, far from the Since field. Fix: helper text under that input.
**U25 (low, all filters).** Placeholders are clipped ("title, id, issue, reaso"). Fix: shorter placeholders.

## Overview
**U6 (also Queue, History, Job; medium).** Titles are cut mid-sentence with no ellipsis ("priority tag kept here; the", "(README", "the header"). Fix: cut at a word, add an ellipsis, full text in `title` and on the job page.
**U7 (Next up, heavy lane; medium).** "Why they wait" clauses have no punctuation and read as one run-on. Fix: one clause per line, each ending in a period.
**U8 (mini card, "Queue" row; medium).** A six-line note sits in the narrow value column as if it were a metric. Fix: a muted note spanning the card under the list, no row label.
**U20 (low).** The numbered queue list has no label, unlike "Health" and "Resources". Fix: "Queue order" sub-heading.
**U17 (low).** "98 C" has no degree sign and wraps "99 / C" at 390. Fix: "99 °C", non-breaking space.
**U19 (low).** Hosts puts the disclosure before the sort note; Next up puts it after. Fix: sort note first everywhere.
**U18 (390, low).** Six nav items wrap to two rows. Fix: label "Issues" and tighter padding to fit one row.

## History
**U3 (1300; high).** Failed rows print a verdict with full paths (7 lines), so one row equals eight normal rows. Fix: clamp to 2 lines, cut the path in the middle (rule 6), full text in `title` and the job page.

## Issues and PRs
**U4 (1300; medium).** Title, the main column, is the narrowest (about 220 px, 5 to 7 lines) while Updated and Jobs have empty space. Item breaks inside the name ("tae898/humem- / ops#347"). Fix: Item `short` (no wrap), Title `long` taking spare width, Jobs sized to content.
**U5 (Pulls, 1300; medium).** Jobs cell is clipped at the right edge, and Title breaks code names mid-word (`create_ve / rtices`). Fix: wider minimum for Jobs and Title; break only after `.`, `_`, `/` via `<wbr>`.
**U12 (390 and 1300; medium).** Two tab rows with equal weight and underline; at 390 the top tabs stack like a list. Fix: shorter labels ("Ours 165", "Others 79") in one row; second level smaller.
**U22 (Other tab; low).** A bare "tae898" under "Last comment", and "My last word" repeats the same time. Fix: "by tae898"; show My last word only when it differs.
**U23 (Issues tab; low).** Every row repeats "tae898", "issue, open", a "no job" badge and "KST". Fix: hoist constants as the Pulls tab does ("The same in every row"); badge only when a job exists.

## Health
**U13 (1300; medium).** Database card is half width, right half empty, path breaks "controlplane.d / b". Fix: break only after `/`; facts in two columns at full width.
**U14 (Health, Job; medium).** Two-column tables ("Last deploys", Job "State changes") stretch over 1250 px, so Time and Commit (From and To) are 500 to 800 px apart. Fix: `width: fit-content; max-width: 100%` for narrow tables.
**U15 (medium).** Memory, GitHub access and Snapshots numbers are left aligned in the text face; Age mixes "86 s ago" and "2 min ago". Fix: `.hm-num`; one unit per column.
**U16 (low).** Card title "Database" is larger than the h3 "Last deploys"; "GitHub watcher" repeats its heading; the page status is plain bold text. Fix: card titles at h3 size, drop the repeat, use a `.hm-badge` for status.

## Inbox
**U24 (low).** Empty page: "0 events." then an italic sentence saying the same. Fix: drop the count when empty; upright text.

## Fix size
Small CSS or markup: U4, U5, U6, U7, U9, U11, U13, U14, U15, U16, U17, U18, U19, U20, U22, U24, U25.
Design decision: U1 (stacked phone rows), U2 (merged Time column), U3 (History failure text), U8 (where notes live), U10 (phone filters), U12 (tab hierarchy), U23 (which constants to hoist).
