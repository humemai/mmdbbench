"""The vector lane of the next MMDBBench, small size (humemai/mmdbbench#118, #265).

The rules are in PREREG-vector-lane.md and were committed before this code. Modules:

    datasets   readers for the published files, the manifest check, the dataset specs
    scoring    recall by score, the operating-point rule, latency summaries
    engines    one loader, index build and search per engine
    cell       one repetition of one cell, as rows
    schedule   the cells of the whole-host parallel study and its A/A control
    queue_run  the parallel pass: the shared queue over cells (experiments/shared_queue.py)
    containers labels, signal handlers and the sweep that remove a cell's container on every exit path
    verdict    the mixed-load figure per cell and the A/A control
"""
