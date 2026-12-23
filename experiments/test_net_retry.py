import io
import urllib.error

import net_retry
import pytest


def failing(errors):
    calls = []

    def fn():
        calls.append(1)
        if len(calls) <= len(errors):
            raise errors[len(calls) - 1]
        return "data"

    return fn, calls


def http_error(code):
    return urllib.error.HTTPError("https://example.invalid/f", code, "x", {}, io.BytesIO())


@pytest.fixture
def pauses(monkeypatch):
    got = []
    monkeypatch.setattr(net_retry.time, "sleep", got.append)
    return got


def test_network_errors_and_5xx_are_tried_again_with_a_growing_pause(pauses):
    fn, calls = failing([ConnectionResetError(104, "reset"), urllib.error.URLError("refused"), http_error(503)])
    assert net_retry.retried(fn, "u") == "data"
    assert len(calls) == 4 and pauses == [5, 10, 15]


def test_the_fifth_failure_is_raised(pauses):
    fn, calls = failing([TimeoutError("slow")] * 9)
    with pytest.raises(TimeoutError):
        net_retry.retried(fn, "u")
    assert len(calls) == 5 and pauses == [5, 10, 15, 20]


@pytest.mark.parametrize("error", [http_error(404), http_error(429), OSError(28, "disk full"), ValueError("x")])
def test_any_other_error_is_the_answer(pauses, error):
    fn, calls = failing([error])
    with pytest.raises(type(error)):
        net_retry.retried(fn, "u")
    assert len(calls) == 1 and not pauses
