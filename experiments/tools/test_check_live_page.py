"""Test of check_live_page.py with a fake network: a 404, a bad anchor and a rendered template fail; a bot-blocking outside site is only reported."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_live_page as C  # noqa: E402

PAGE = "https://humem.ai/research/mmdbbench"
HTML = """<html><body><h2 id="tables">Tables</h2><a name="old"></a>
<a href="#tables">ok anchor</a><a href="/research/mmdbbench#tables">same page</a><a href="#gone">bad anchor</a>
<a href="/about">about</a><a href="https://docs.humem.ai/mmdbbench/contribute/">broken guide</a>
<a href="https://github.com/humemai/mmdbbench/blob/main/x.py">gh</a><a href="https://example.org/bot">bot</a>
<a href="https://github.com/humemai/mmdbbench/blob/main/experiments/results/dense_mp5_<pin>">src</a>
<a href="mailto:info@humem.ai">mail</a><link href="/style.css"><script src="/a.js"></script></body></html>"""


def fake(table):
    return lambda url: table.get(url, (200, ""))


def test_parse_reads_links_with_their_text_and_ids():
    p = C.parse(HTML)
    assert [h for h, _ in p.links][:3] == ["#tables", "/research/mmdbbench#tables", "#gone"]
    assert (
        p.ids == {"tables", "old"} and ("/about", "about") in p.links and not any("style.css" in h for h, _ in p.links)
    )


def test_judge_sorts_failures_from_reports():
    p = C.parse(HTML)
    table = {
        "https://docs.humem.ai/mmdbbench/contribute/": (404, ""),
        "https://example.org/bot": (403, ""),
        "https://github.com/humemai/mmdbbench/blob/main/x.py": (503, ""),
    }
    fails, notes = C.judge(p.links, p.ids, PAGE, ask=fake(table))
    reasons = {h: r for h, _, r in fails}
    assert reasons["#gone"].startswith("no element with id `gone`")
    assert reasons["https://docs.humem.ai/mmdbbench/contribute/"] == "HTTP 404"
    assert any("<pin>" in h and "template" in r for h, r in reasons.items())
    assert len(fails) == 3
    assert {h for h, _, _ in notes} == {
        "https://example.org/bot",
        "https://github.com/humemai/mmdbbench/blob/main/x.py",
    }


def test_a_404_fails_even_on_an_outside_site_and_an_own_host_that_is_down_fails():
    links = [("https://example.org/gone", "x"), ("https://docs.humem.ai/", "docs")]
    fails, notes = C.judge(
        links,
        set(),
        PAGE,
        ask=fake({"https://example.org/gone": (404, ""), "https://docs.humem.ai/": (0, "URLError: down")}),
    )
    assert len(fails) == 2 and not notes


def test_ask_retries_a_transient_status_and_gives_up_on_a_404():
    calls = []

    def flaky(url, method):
        calls.append(method)
        return (503, "") if len(calls) < 5 else (200, "")

    assert C.ask("https://x/", fetch=flaky, sleep=lambda s: None) == (200, "")
    calls.clear()
    assert C.ask("https://x/", fetch=lambda u, m: (404, ""), sleep=lambda s: None) == (404, "")


def test_ask_falls_back_from_head_to_get():
    seen = []

    def f(url, method):
        seen.append(method)
        return (405, "") if method == "HEAD" else (200, "")

    assert C.ask("https://x/", fetch=f, sleep=lambda s: None) == (200, "") and seen == ["HEAD", "GET"]


def test_a_page_with_no_links_fails(tmp_path):
    f = tmp_path / "p.html"
    f.write_text("<html><body>nothing</body></html>")
    assert C.main(["--html", str(f)]) == 1
