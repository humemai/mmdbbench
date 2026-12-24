"""The workers follow from the given cores and a fake sysfs tree (humemai/mmdbbench#934)."""

import pytest

import shared_queue as sq
import worker_sets as ws


def fake_host(monkeypatch, root, cores, kinds=None, given=None):
    """A sysfs tree: `cores` lists the threads of each physical core, `kinds` maps cpu_core / cpu_atom to a cpu list. `given` is HUMEM_HOST_CPUS
    (default: every cpu of the tree)."""
    for threads in cores:
        for c in threads:
            d = root / "system" / "cpu" / f"cpu{c}" / "topology"
            d.mkdir(parents=True, exist_ok=True)
            (d / "thread_siblings_list").write_text(sq.format_cpus(threads) + "\n")
    for name, cpus in (kinds or {}).items():
        (root / name).mkdir(parents=True, exist_ok=True)
        (root / name / "cpus").write_text(cpus + "\n")
    monkeypatch.setattr(ws, "SYSFS", str(root))
    monkeypatch.setenv("HUMEM_HOST_CPUS", given or sq.format_cpus(c for t in cores for c in t))


# 6 fast cores with two threads each (cpus 0-11), 8 slow cores with one (12-19)
HYBRID = [(i, i + 1) for i in range(0, 12, 2)] + [(c,) for c in range(12, 20)]
HYBRID_KINDS = {"cpu_core": "0-11", "cpu_atom": "12-19"}


def sets(n):
    slots, share, placement, kind, idle = ws.worker_sets(n)
    return (slots, share, sq.format_cpus(placement)), kind, {k: sq.format_cpus(v) for k, v in idle.items()}


def test_two_kinds_and_two_threads_per_fast_core(monkeypatch, tmp_path):
    fake_host(monkeypatch, tmp_path, HYBRID, HYBRID_KINDS)
    slow = {"efficiency cores": "12-19"}
    assert sets(1) == ((6, 2, "0-11"), "performance cores", slow)
    assert sets(3) == ((1, 6, "0-11"), "performance cores", slow)


def test_a_job_that_holds_only_slow_cores_places_every_worker_on_all_of_them(monkeypatch, tmp_path):
    fake_host(monkeypatch, tmp_path, HYBRID, HYBRID_KINDS, given="12-19")
    assert sets(3) == ((1, 3, "12-19"), "efficiency cores", {})


def test_one_thread_per_core(monkeypatch, tmp_path):
    fake_host(monkeypatch, tmp_path, [(c,) for c in range(8)])
    assert sets(1) == ((8, 1, "0-7"), "cores of one kind", {})
    assert sets(3) == ((1, 3, "0-7"), "cores of one kind", {})


def test_one_kind_with_two_threads_per_core_numbered_apart(monkeypatch, tmp_path):
    fake_host(monkeypatch, tmp_path, [(c, c + 6) for c in range(6)])
    assert sets(1)[0] == (6, 2, "0-11")
    assert sets(3)[0] == (1, 6, "0-11")


def test_a_core_of_which_only_one_thread_is_given_stays_idle(monkeypatch, tmp_path):
    fake_host(monkeypatch, tmp_path, HYBRID, HYBRID_KINDS, given="0-2")
    assert sets(1) == ((1, 2, "0-1"), "performance cores", {"only part of the core given": "2"})


def test_without_humem_host_cpus_the_affinity_is_used(monkeypatch, tmp_path):
    fake_host(monkeypatch, tmp_path, [(0,), (1,), (2,)])
    monkeypatch.delenv("HUMEM_HOST_CPUS")
    monkeypatch.setattr(ws.os, "sched_getaffinity", lambda pid: {1, 2})
    assert sets(1)[0] == (2, 1, "1-2")


def test_cores_with_different_thread_counts_have_no_share(monkeypatch, tmp_path):
    fake_host(monkeypatch, tmp_path, [(0, 1), (2,), (3,)])
    with pytest.raises(sq.QueueError, match="different numbers of threads"):
        ws.worker_sets(1)


def test_too_few_cores_and_unknown_cpus_are_refused_with_the_reason(monkeypatch, tmp_path):
    fake_host(monkeypatch, tmp_path, HYBRID, HYBRID_KINDS, given="0-3")
    with pytest.raises(sq.QueueError, match=r"needs 3 whole physical core\(s\) of one kind, and cpus 0-3 hold 2"):
        ws.worker_sets(3)
    monkeypatch.setenv("HUMEM_HOST_CPUS", "0,2")  # one thread of each of two cores
    with pytest.raises(sq.QueueError, match="hold 0"):
        ws.worker_sets(1)
    monkeypatch.setenv("HUMEM_HOST_CPUS", "40")
    with pytest.raises(sq.QueueError, match="no CPU topology for cpu 40"):
        ws.worker_sets(1)


def test_queue_config_takes_the_sets_and_needs_budget_and_margin(monkeypatch, tmp_path, capsys):
    fake_host(monkeypatch, tmp_path, HYBRID, HYBRID_KINDS)
    cfg = ws.queue_config(56, 256, ws.EIGHT_CLIENT_CORES)
    assert (cfg.n, cfg.share, cfg.placement) == (1, 6, "0-11") and cfg.budget_mb == 56 * 1024
    assert (
        "workers: 1 of 6 cpus each, all placed on cpus 0-11 (physical cores per worker: 3, performance cores); idle cpus: 12-19"
        in capsys.readouterr().out
    )
    with pytest.raises(sq.QueueError, match="no default"):
        ws.queue_config(None, 256)


def test_the_command_prints_the_cpus_of_the_workers(monkeypatch, tmp_path, capsys):
    fake_host(monkeypatch, tmp_path, HYBRID, HYBRID_KINDS)
    assert ws.main() == 0
    assert capsys.readouterr().out == "0-11\n"
    monkeypatch.setenv("HUMEM_HOST_CPUS", "0")
    assert ws.main() == 1 and "QUEUE_CONFIG: too few cores" in capsys.readouterr().err


def test_the_8_client_slots_are_two_shares_of_the_placement_at_least_one(monkeypatch, tmp_path):
    fake_host(monkeypatch, tmp_path, [(c, c + 12) for c in range(12)])
    assert sets(1)[0] == (12, 2, "0-23") and sets(3)[0] == (2, 6, "0-23")
    monkeypatch.setenv("HUMEM_HOST_CPUS", "0-2,12-14")
    assert sets(3)[0] == (1, 6, "0-2,12-14")
