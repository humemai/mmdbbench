"""plan.py: what is specific to the cold-start study (PREREG.md): one unit, the arms, the pairs, the figures. study.py, cell.py and score.py import it.

Arms (fresh JVM process each, arm order rotated per round): the wheel id points at the pins of config.env (W1 = the release before the class-data-sharing archive,
W2 = the latest wheel with the archive)."""
import os

UNITS = ("c1",)
NIGHTS = {"main": 3}
SCALES = {"full": 1, "smoke": 50, "dry": 100}
# arm: (wheel id, -Xshare:off added to the JVM arguments, a CDS archive file must be mapped by the process, what it is)
ARMS = {
    "A": ("W1", False, False, "W1 as shipped, no archive in the wheel (the reference of the issue)"),
    "B": ("W2", False, True, "W2 as shipped, archive in the wheel, JVM default -Xshare:auto"),
    "C": ("W2", True, False, "W2 with -Xshare:off: the same wheel without the archive"),
    "Y": ("W2", False, True, "W2 again: A/A control of B against C"),
    "Z": ("W1", False, False, "W1 again: A/A control of the pairs against A"),
}
ARM_ORDER = "ABCYZ"
# pair name: (reference arm, compared arm, A/A reference arm, A/A compared arm, gating). The ratio is compared / reference.
PAIRS = {
    "B/A": ("A", "B", "A", "Z", True),    # the wheel with the archive against the release without it (the issue's before and after)
    "B/C": ("C", "B", "B", "Y", True),    # the archive alone: the same wheel with and without it
}
GATE = ("first_query_s", "q10_s", "q20_s", "rss_open_mib", "rssanon_open_mib", "open_s", "import_s")
REPORTED = ("q02_s", "q05_s", "q_med_s", "ready_s", "rss_q20_mib", "rss_idle_mib", "rssanon_idle_mib", "pss_idle_mib", "close_s", "peak_rss_mib")
NAME = {"c1": "100,000 documents, unique index, one SELECT text 120 times"}
FIRST_GUESS_S = {"c1": 240}
TEMPLATE_SCRIPT = "tmpl.py"


def units(study):
    return UNITS


def reps(unit):
    return int(os.environ["KIT_REPS"])


def wheel_ids():
    return sorted({a[0] for a in ARMS.values()})


def sidecars(unit, k):
    return []


def scale_env(scale):
    return {"SCALE": str(SCALES[scale])}


def cell_env(unit, study):
    return {}
