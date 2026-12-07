"""The analytics options of the graph roster (humemai/mmdbbench#272): per engine, the structure that changes graph analytics, its arms, and what it needs.

Some engines build an analytics structure (a columnar or compressed view of the graph) and the result of an analytics query depends on whether it exists. The
lane therefore runs an engine that has such an option in two arms, `on` and `off`, as separate cells of the same engine, and prints the arm on the row
(`analytics_option`). An engine without an option has one arm, `default`. This file is the registration of that: what each engine's option is, and the five
things that decide whether the arms are fair (the registration of #272, point 2): how it is created, what it is by default, what keeping it current costs,
what memory it takes and whether the property columns are part of it.

A field that nobody has read from the vendor's documentation at the pinned version says `not read yet`, and the engine's row is not part of the registration
(PREREG section 3) until its adapter pull request has filled every field and cited the page it read. A field that the harness measures says what is measured and where it is written on the row. Nothing here is a result.
"""

ARMS_WITH_OPTION = ("on", "off")
ARM_DEFAULT = ("default",)
FIELDS = ("creation", "default", "keep_current", "memory", "property_columns")
NOT_READ = "not read yet"
NOT_MEASURED = "not measured yet"

# engine key (the registry keys of `graph_engines`) -> {"option": name or None, "arms": tuple, FIELDS..., "source": where the words come from}
OPTIONS = {
    "sqlite": {
        "option": None, "arms": ARM_DEFAULT,
        "creation": "none: tables and the indexes of `graph_engines.index_plan`", "default": "the row store of the engine",
        "keep_current": "not applicable", "memory": "not applicable", "property_columns": "not applicable",
        "source": "this kit: a reference engine on plain tables, no graph option"},
    "duckdb": {
        "option": None, "arms": ARM_DEFAULT,
        "creation": "none: tables and the indexes of `graph_engines.index_plan`", "default": "the engine's own storage",
        "keep_current": "not applicable", "memory": "not applicable", "property_columns": "not applicable",
        "source": "this kit: a reference engine on plain tables, no graph option; the DuckPGQ arm of the same engine is the roster row `duckdb_duckpgq`"},
    "arcadedb_embedded": {
        "option": "Graph Analytical View", "arms": ARMS_WITH_OPTION,
        "creation": "`CREATE GRAPH ANALYTICAL VIEW <name> VERTEX TYPES (...) EDGE TYPES (...) PROPERTIES (...) EDGE PROPERTIES (...) UPDATE MODE OFF`; the engine reports READY when built",
        "default": "no view exists until the statement runs; the planner uses a view only when it covers every vertex and edge type a query reads",
        "keep_current": f"the 26.12 arm ran `UPDATE MODE OFF` (the view is not updated by writes); the cost under the other update modes: {NOT_MEASURED}",
        "memory": f"{NOT_MEASURED}; the build time is priced on the row as `gav_build_s`",
        "property_columns": "yes: the `PROPERTIES` and `EDGE PROPERTIES` clauses name the columns that are part of the view",
        "source": "experiments/l2_graph.py (`_gav_ddl`, `GAV_PROPERTIES`) and PAGE-SPEC section on the ablation (the harness that measured the 26.12 arms)"},
    "arcadedb_server": {
        "option": "Graph Analytical View", "arms": ARMS_WITH_OPTION,
        "creation": "as arcadedb_embedded, through the server's SQL endpoint", "default": "as arcadedb_embedded",
        "keep_current": "as arcadedb_embedded", "memory": "as arcadedb_embedded, in the server's heap", "property_columns": "as arcadedb_embedded",
        "source": "experiments/l2_graph.py (`ArcadeGraphServer`)"},
    "duckdb_duckpgq": {
        "option": f"graph structure built by the extension: {NOT_READ}", "arms": ("default",),
        "creation": NOT_READ, "default": NOT_READ, "keep_current": NOT_READ, "memory": NOT_READ, "property_columns": NOT_READ,
        "source": "the extension's documentation at the pinned version: to read"},
    "ladybugdb": {
        "option": f"none found; the storage is columnar by design: {NOT_READ}", "arms": ARM_DEFAULT,
        "creation": NOT_READ, "default": NOT_READ, "keep_current": NOT_READ, "memory": NOT_READ, "property_columns": NOT_READ,
        "source": "the vendor's documentation at the pinned version: to read"},
    "memgraph": {
        "option": f"storage mode (transactional or analytical): {NOT_READ}", "arms": ARM_DEFAULT,
        "creation": NOT_READ, "default": NOT_READ, "keep_current": NOT_READ, "memory": NOT_READ, "property_columns": NOT_READ,
        "source": "the vendor's documentation at the pinned version: to read; whether a storage mode is an analytics option in the sense of #272 is part of it"},
    "neo4j": {
        "option": f"in-memory graph projection (a separate library or edition): {NOT_READ}", "arms": ARM_DEFAULT,
        "creation": NOT_READ, "default": NOT_READ, "keep_current": NOT_READ, "memory": NOT_READ, "property_columns": NOT_READ,
        "source": "the vendor's documentation and the pinned image's edition: to read"},
    "arangodb": {
        "option": f"none found: {NOT_READ}", "arms": ARM_DEFAULT,
        "creation": NOT_READ, "default": NOT_READ, "keep_current": NOT_READ, "memory": NOT_READ, "property_columns": NOT_READ,
        "source": "the vendor's documentation at the pinned version: to read"},
    "postgresql_age": {
        "option": f"none found: {NOT_READ}", "arms": ARM_DEFAULT,
        "creation": NOT_READ, "default": NOT_READ, "keep_current": NOT_READ, "memory": NOT_READ, "property_columns": NOT_READ,
        "source": "the extension's documentation at the pinned version: to read"},
    "surrealdb": {
        "option": f"none found: {NOT_READ}", "arms": ARM_DEFAULT,
        "creation": NOT_READ, "default": NOT_READ, "keep_current": NOT_READ, "memory": NOT_READ, "property_columns": NOT_READ,
        "source": "the vendor's documentation at the pinned version: to read"},
    "mongodb": {
        "option": f"none found: {NOT_READ}", "arms": ARM_DEFAULT,
        "creation": NOT_READ, "default": NOT_READ, "keep_current": NOT_READ, "memory": NOT_READ, "property_columns": NOT_READ,
        "source": "the vendor's documentation at the pinned version: to read"},
}


def problems():
    """Every engine of the registry has an entry with an option name, its arms and the five fields; an engine with two arms names both."""
    out = []
    for k, o in OPTIONS.items():
        for f in ("option", "arms", "source") + FIELDS:
            if f not in o or (f != "option" and not o[f]):
                out.append(f"{k}: no {f}")
        if o.get("arms") not in (ARMS_WITH_OPTION, ARM_DEFAULT) and o.get("arms") != ("default",):
            out.append(f"{k}: arms {o.get('arms')!r}")
    return out


def arm_row(engine, arm=None):
    """What a row says about the option: `{"option", "arm"}`. An engine with two arms must be given the one it runs."""
    o = OPTIONS[engine]
    arms = o["arms"]
    if arm is None:
        arm = arms[0]
    if arm not in arms:
        raise ValueError(f"{engine} has the arms {arms}, not {arm!r}")
    return {"option": o["option"], "arm": arm}


def registered(o):
    """An engine's row is registered when no field and no source says `not read yet`."""
    return not any(NOT_READ in str(o[f]) for f in ("option", "source") + FIELDS)


def pending():
    """The engines whose row is not registered yet: their adapter pull request fills it before the engine's first timed row."""
    return [k for k, o in OPTIONS.items() if not registered(o)]


def markdown():
    """The registration table of PREREG-graph-lanes.md section 3 (generated, so the file and the code cannot differ): the registered rows only."""
    lines = ["| engine | option | arms | creation | default | keeping it current | memory | property columns |", "|---|---|---|---|---|---|---|---|"]
    for k, o in OPTIONS.items():
        if not registered(o):
            continue
        lines.append(f"| {k} | {o['option'] or 'none'} | {', '.join(o['arms'])} | " + " | ".join(o[f] for f in FIELDS) + " |")
    return "\n".join(lines)
