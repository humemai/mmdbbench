#!/usr/bin/env python3
"""Check the live MMDBBench page: every link answers and every in-page anchor exists (humemai/mmdbbench#124).

#124 found two broken links on the live page (the contribution guide without `/latest/`, and a source path with a literal `<pin>` rendered as a link)
and found them by reading. This reads the page the way a visitor's browser does and asks each link once a day (live-page-links.yml).

    uv run --no-project python tools/check_live_page.py [--url URL] [--html FILE] [--markdown]

WHAT FAILS (exit 1): the page does not answer; a link answers 404 or 410; a link of this project's own hosts (humem.ai, docs.humem.ai) does not answer;
an anchor (`#name`, or `/research/mmdbbench#name`) has no element with that id; a link text or address that is a template (`<pin>`, `{name}`).
WHAT IS ONLY REPORTED: another site that answers 403, 429 or 5xx, or times out, after three tries (a site that turns a script away, as GitHub did with
503 on 2026-11-29: both files existed). `mailto:` links are not asked.
"""

import argparse
import html.parser
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

PAGE = "https://humem.ai/research/mmdbbench"
OWN_HOSTS = ("humem.ai", "www.humem.ai", "docs.humem.ai")
ATTEMPTS = 3
WAIT_S = 5
TIMEOUT_S = 30
UA = "Mozilla/5.0 (compatible; mmdbbench-link-check; +https://github.com/humemai/mmdbbench)"


class Page(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.ids, self._open = [], set(), None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.add(a["id"])
        if tag == "a" and a.get("name"):
            self.ids.add(a["name"])
        if tag == "a" and a.get("href") is not None:
            self._open = [a["href"], ""]

    def handle_data(self, data):
        if self._open is not None:
            self._open[1] += data

    def handle_endtag(self, tag):
        if tag == "a" and self._open is not None:
            self.links.append(tuple(self._open))
            self._open = None


def parse(text: str) -> Page:
    p = Page()
    p.feed(text)
    p.close()
    return p


def fetch(url: str, method: str = "GET") -> tuple:
    """(status, body or '') of one request; a network failure is status 0 with the reason in the body."""
    req = urllib.request.Request(url, method=method, headers={"User-Agent": UA, "Accept": "*/*"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
            return r.status, (r.read().decode("utf-8", "replace") if method == "GET" else "")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return 0, f"{type(e).__name__}: {e}"


def ask(url: str, fetch=fetch, sleep=time.sleep) -> tuple:
    """The status a link settles on: HEAD, then GET when HEAD is refused, up to ATTEMPTS tries for a status that may pass (0, 403, 429, 5xx)."""
    status, note = 0, ""
    for attempt in range(ATTEMPTS):
        status, note = fetch(url, "HEAD")
        if status in (0, 400, 403, 405, 429) or status >= 500:
            status, note = fetch(url, "GET")
        if status and status < 400:
            return status, ""
        if status in (404, 410):
            return status, ""
        if attempt + 1 < ATTEMPTS:
            sleep(WAIT_S)
    return status, note


def judge(links, ids, page_url, ask=ask) -> tuple:
    """(failures, reported) for the page's links: tuples of (address, text, reason)."""
    fails, notes, todo = [], [], {}
    base = urllib.parse.urlsplit(page_url)
    for href, text in links:
        href, text = href.strip(), " ".join(text.split())
        if re.search(r"<[A-Za-z_][\w-]*>|\{[A-Za-z_]\w*\}", href + " " + text):
            fails.append((href, text, "a template placeholder is rendered as a link"))
            continue
        if href.startswith(("mailto:", "tel:", "javascript:")) or not href:
            continue
        url = urllib.parse.urljoin(page_url, href)
        u = urllib.parse.urlsplit(url)
        if u.fragment and (u.netloc, u.path) == (base.netloc, base.path):
            if u.fragment not in ids:
                fails.append((href, text, f"no element with id `{u.fragment}` on the page"))
            continue
        todo.setdefault(url.split("#")[0], []).append((href, text))
    with ThreadPoolExecutor(max_workers=8) as pool:
        answers = dict(zip(todo, pool.map(ask, todo)))
    for url, uses in todo.items():
        status, note = answers[url]
        own = urllib.parse.urlsplit(url).hostname in OWN_HOSTS
        for href, text in uses:
            if status and status < 400:
                continue
            reason = f"HTTP {status}" if status else f"no answer ({note[:100]})"
            (fails if status in (404, 410) or own else notes).append((href, text, reason))
    return fails, notes


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--url", default=PAGE)
    ap.add_argument("--html", help="read the page from this file instead of the network (links are still asked)")
    ap.add_argument("--markdown", action="store_true")
    args = ap.parse_args(argv)
    if args.html:
        text = open(args.html, encoding="utf-8").read()
    else:
        status, text = fetch(args.url)
        if status != 200 or not text:
            print(f"FAIL {args.url} answered {status}: the page itself is not there")
            return 1
    page = parse(text)
    if not page.links:
        print(f"FAIL no link found on {args.url}: a check of nothing is not a pass")
        return 1
    fails, notes = judge(page.links, page.ids, args.url)
    print(f"{args.url}: {len(page.links)} links, {len(page.ids)} ids, {len(fails)} failing, {len(notes)} only reported")
    for kind, rows in (("FAIL", fails), ("note", notes)):
        for href, label, reason in rows:
            print(f"  {kind} {href} ({label[:50]}): {reason}")
    if args.markdown and (fails or notes):
        print("\n| | Link | Reason |\n|---|---|---|")
        print("\n".join(f"| {k} | `{h}` | {r} |" for k, rows in (("fail", fails), ("note", notes)) for h, _, r in rows))
    if not fails:
        print("ok: every link answers and every anchor exists")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
