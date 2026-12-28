"""Which engine answered the timed reads of a HumemDB cell, as `read_engines` on its row (humemai/mmdbbench#1020).

HumemDB answers a read from SQLite or from its DuckDB copy, and can report which on the cursor or Cypher result (`engine`, from 0.7.0). `watch` puts a counting connection in
the place of `eng.cx` right before the timed executions of a read cell, and `stop` puts the plain one back right after them. The field counts statements, not executions: a
query of three statements adds three per execution.

Counting costs about 0.3 microseconds per statement inside the clock: under 2 percent of the fastest query cell on tiny data, but a tenth of a read by key in a tight loop. So the
cells that time each query by itself are watched. On every other HumemDB row (the table and document lanes' reads by key, writes, key-value,
several clients, a cell that ended before its timed part) the field is null: not recorded, and not a statement about the engine. After an error it holds what was counted until
then. A row that the time cap writes while a query still runs has no such field.
"""

FIELD = "read_engines"


class Watched:
    """A HumemDB connection that counts the engine of every `execute` and `cypher`; everything else goes to the connection itself."""

    def __init__(self, cx):
        self.plain = cx
        self.counts = {}
        self._execute, self._cypher = cx.execute, cx.cypher

    def __getattr__(self, name):
        return getattr(self.plain, name)

    def execute(self, *args):
        cursor = self._execute(*args)
        engine = getattr(cursor, "engine", None)
        self.counts[engine] = self.counts.get(engine, 0) + 1
        return cursor

    def cypher(self, *args, **params):
        result = self._cypher(*args, **params)
        engine = getattr(result, "engine", None)
        self.counts[engine] = self.counts.get(engine, 0) + 1
        return result


def is_humemdb(eng):
    return type(getattr(eng, "cx", None)).__module__.split(".")[0] == "humemdb"


def watch(eng):
    """Count from here on; nothing for another database."""
    if is_humemdb(eng):
        eng.cx = Watched(eng.cx)


def stop(eng, row):
    """The counts since `watch` go on the row, and the engine has its plain connection again; nothing when `watch` did nothing."""
    if isinstance(getattr(eng, "cx", None), Watched):
        # A partial map understates the work. HTTP can return a correct answer without naming its engine.
        counts = eng.cx.counts
        row[FIELD] = dict(sorted(counts.items())) if counts and None not in counts else None
        eng.cx = eng.cx.plain
