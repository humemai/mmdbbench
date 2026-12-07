"""gen_amend2.py (2026-11-06): README amendments of the tier-3 laptop studies of the 26.11.1 re-pin wave (extends gen_amend.py; same COMMON text and token).
Run: uv run --no-project python -I gen_amend2.py   (importing gen_amend rewrites tier-1 files with identical content)"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_amend as g

S2 = {
    "durability-wal-ab-laptop-20261026": dict(
        out="ab",
        before="the 4d012f3114 + e353330c5c pair (CI wheels, 26.11.1.dev0; the native wheel linked engine 26.10.2)",
        specific="Arms are settings inside one wheel and each wheel is scored on its own, so the pair change only moves both wheels onto the release files. Both wheels now ship the group-commit setting (txWalGroupCommit); no arm for it is added here (a README amendment before the run would be needed). BASE moves to `~/build-scratch/durability-wal-ab-pair-release-26.11.1`.",
        archive="dry, dry.log and dry_report.out moved to dry-pair-4d012f3114/",
        claims="the WAL, flush-level and page-cache tips of the durability docs per wheel, per the rule above.",
    ),
    "index-types-read-ab-laptop-20261026": dict(
        out="ab",
        before="the 4d012f3114 + e353330c5c pair (CI wheels, 26.11.1.dev0)",
        specific="Arms are index types inside one wheel; the pair change only moves both wheels onto the release files. BASE moves to `~/build-scratch/index-types-read-ab-pair-release-26.11.1` and its 12 templates are built by `tpl.sh` (the dry run builds its own first, the timed run builds the missing ones inside its first hold).",
        archive="dry, dry.log and dry_report.out moved to dry-pair-4d012f3114/",
        claims="the read-side column of the index recommendation (UNIQUE, UNIQUE_HASH, NOTUNIQUE) per wheel, per the rule above.",
    ),
    "bulk-update-delete-ab-laptop-20261026": dict(
        out="ab",
        before="the 4d012f3114 + e353330c5c pair (CI wheels, 26.11.1.dev0)",
        specific="The release native wheel contains #194 (`save()` refuses to overwrite a record changed after it was read, fingerprint taken lazily), which changes what the record-API loop arm times on native; figures therefore describe the release `save()`. The 1M-document templates are rebuilt by `prebuild.sh` (queue line `rel-prebuild-bulk-update-delete`). BASE moves to `~/build-scratch/bulk-update-delete-ab-pair-release-26.11.1`.",
        archive="dry, dry.log and dry_report.out moved to dry-pair-4d012f3114/",
        claims="the bulk UPDATE and DELETE recommendation and the record-API loop cost per wheel, per the rule above.",
    ),
    "ingest-index-matrix-ab-laptop-20261026": dict(
        out="ab",
        before="the 4d012f3114 + e353330c5c pair (CI wheels, 26.11.1.dev0)",
        specific="This study runs last of the wave (TRIAGE-held-studies-20261104.md: weakest value per hour, first to cut when the lane is short). The pair change moves both wheels onto the release files; arms are index and load settings inside one wheel. BASE moves to `~/build-scratch/ingest-index-matrix-ab-pair-release-26.11.1`.",
        archive="dry and dry.log moved to dry-pair-4d012f3114/",
        claims="the per-wheel ingest and index recommendation table that resolves the import.md contradiction, per the rule above.",
    ),
}
for study, v in S2.items():
    text = g.COMMON.format(**v)
    assert g.TOKEN in text and "{" not in text.replace("<", "").replace(">", ""), study
    with open(os.path.join(g.HERE, "repin-amend", study + ".md"), "w") as f:
        f.write(text + "\n")
    print("wrote", study)
