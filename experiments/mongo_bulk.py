"""The documented bulk loader of MongoDB for the lane classes that store their data in collections: `mongoimport` (the database tools shipped in the pinned image) fed with
newline-delimited Extended JSON on its standard input through `docker exec -i`. Shared by the time-series and graph lane classes (humemai/mmdbbench#333, #330)."""

import subprocess
import hostjob

WORKERS_MAX = 8


def import_workers(cpus):
    """One insertion worker per core of the cell (`hostjob.cores_of`), at most 8."""
    return max(1, min(WORKERS_MAX, hostjob.cores_of(cpus)))


def write_concern(strict):
    return "{w: 1, j: %s}" % ("true" if strict else "false")


def import_files(cname, db, files, cpus, strict, auth=()):
    """`files` is {collection: path of an NDJSON file}. One `mongoimport` process per collection runs at once; raises with the tail of the tool's output when one fails. `auth` is extra arguments of the tool (the user, password and `--authenticationDatabase` of a server with access control)."""
    procs = {}
    handles = []
    try:
        for coll, path in files.items():
            fh = open(path, "rb")
            handles.append(fh)
            procs[coll] = subprocess.Popen(
                [
                    "docker",
                    "exec",
                    "-i",
                    cname,
                    "mongoimport",
                    "--db",
                    db,
                    "--collection",
                    coll,
                    "--numInsertionWorkers",
                    str(import_workers(cpus)),
                    "--writeConcern",
                    write_concern(strict),
                    *auth,
                ],
                stdin=fh,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )
        for coll, p in procs.items():
            out = p.communicate()[0]
            if p.returncode:
                raise RuntimeError(
                    f"mongoimport of {coll} failed (exit {p.returncode}): {out.decode(errors='replace')[-300:]}"
                )
    finally:
        for fh in handles:
            fh.close()
