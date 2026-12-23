"""One retry rule for a file download: a network error or an HTTP 5xx is tried again, anything else is the answer. A checksum is compared by the caller, after the
download, so a wrong file is never fetched again.
"""

import http.client
import ssl
import sys
import time
import urllib.error

TRIES = 5
PAUSE_S = 5  # the pause after try n is n times this
NETWORK_ERRORS = (urllib.error.URLError, http.client.HTTPException, ConnectionError, TimeoutError, ssl.SSLError)


def retried(fn, url, tries=TRIES, pause_s=PAUSE_S):
    """`fn()`, up to `tries` times. An HTTP error under 500 and every other exception are raised at once."""
    for attempt in range(1, tries + 1):
        try:
            return fn()
        except NETWORK_ERRORS as e:
            if attempt == tries or (isinstance(e, urllib.error.HTTPError) and e.code < 500):
                raise
            print(f"download of {url} failed ({e}), try {attempt} of {tries}", file=sys.stderr, flush=True)
            time.sleep(pause_s * attempt)
