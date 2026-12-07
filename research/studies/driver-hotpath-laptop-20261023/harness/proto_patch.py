"""Prototype OUTSIDE the driver repo: monkeypatches arcadedb-driver 0.2.0 (the PyPI wheel, untouched) so ArcadeDBDatabase.query/command take the facade-level
hot path. The same logic as the fork branch (facade/data.py DataUrls, fast_envelope, query_body), kept self-contained so the shipped wheel can be measured with
and without it in fresh processes. Nothing generated is edited: the generated `_build_response` stays the slow path for every response the fast path declines."""
from urllib.parse import quote

import httpx
from arcadedb_driver import ArcadeDBDatabase, QueryEnvelope
from arcadedb_driver._generated.api.command import execute_command
from arcadedb_driver._generated.api.query import execute_query_post
from arcadedb_driver._generated.models.query_response import QueryResponse
from arcadedb_driver._internal.unwrap import unwrap
from arcadedb_driver.facade.data import SESSION_HEADER, to_envelope


class _Urls:
    __slots__ = ("base", "q", "c", "db")

    def __init__(self, name):
        self.db = quote(str(name), safe=""); self.base = None

    def resolve(self, http):
        self.q = http.build_request("POST", "/api/v1/query/" + self.db).url
        self.c = http.build_request("POST", "/api/v1/command/" + self.db).url
        self.base = http.base_url


def _fast(response):
    if response.status_code != 200:
        return None
    try:
        data = response.json()
    except ValueError:
        return None
    if type(data) is not dict:
        return None
    rows = data.get("result")
    if type(rows) is not list or "explain" in data or "explainPlan" in data:
        return None
    try:
        limit = data["limit"]; returned = data["returned"]; truncated = data["truncated"]
    except KeyError:
        return None
    for row in rows:
        if type(row) is not dict:
            return None
    return QueryEnvelope(result=rows, limit=limit, returned=returned, truncated=truncated)


def _urls(self):
    u = self.__dict__.get("_proto_urls")
    if u is None:
        u = self.__dict__["_proto_urls"] = _Urls(self.name)
        self.__dict__["_proto_hdr"] = ({"Content-Type": "application/json"} if self._session_id is None
                                       else {SESSION_HEADER: self._session_id, "Content-Type": "application/json"})
    return u


def query(self, *, language, command, params=None, limit=None):
    http = self._client.get_httpx_client()
    u = _urls(self)
    if u.base is not http.base_url:
        u.resolve(http)
    body = {"command": command, "language": language}
    if limit is not None:
        body["limit"] = limit
    if params is not None:
        body["params"] = dict(params)
    response = http.request("POST", u.q, json=body, headers=self.__dict__["_proto_hdr"])
    env = _fast(response)
    if env is not None:
        return env
    data = unwrap(execute_query_post._build_response(client=self._client, response=response))
    assert isinstance(data, QueryResponse)
    return to_envelope(data)


def command(self, *, language, command, params=None):
    http = self._client.get_httpx_client()
    u = _urls(self)
    if u.base is not http.base_url:
        u.resolve(http)
    body = {"command": command, "language": language}
    if params is not None:
        body["params"] = dict(params)
    response = http.request("POST", u.c, json=body, headers=self.__dict__["_proto_hdr"])
    env = _fast(response)
    if env is not None:
        return env
    data = unwrap(execute_command._build_response(client=self._client, response=response))
    assert isinstance(data, QueryResponse)
    return to_envelope(data)


def install():
    ArcadeDBDatabase.query = query
    ArcadeDBDatabase.command = command
