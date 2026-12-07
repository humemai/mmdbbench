import os, tempfile
import arcadedb_embedded as adb
def meta(tag, create):
    d = tempfile.mkdtemp(prefix="p9_", dir=os.environ["AUD"])
    db = adb.create_database(os.path.join(d,"db"))
    db.command("sql","CREATE VERTEX TYPE Doc"); db.command("sql","CREATE PROPERTY Doc.v ARRAY_OF_FLOATS")
    create(db)
    for idx in db._java_db.getSchema().getIndexes():
        try:
            m = idx.getMetadata()
            print("META", tag, "quant=", str(m.quantizationType), "addHierarchy=", bool(m.addHierarchy), "maxConn=", int(m.maxConnections), "beam=", int(m.beamWidth), "efSearch=", int(m.efSearch), "storeVec=", bool(m.storeVectorsInGraph), "mutRebuild=", int(m.mutationsBeforeRebuild), "ovf=", float(m.neighborOverflowFactor), "alpha=", float(m.alphaDiversityRelaxation))
        except Exception as e: pass
    db.close()
meta("sql_minimal", lambda db: db.command("sql",'CREATE INDEX ON Doc (v) LSM_VECTOR METADATA {"dimensions": 8, "similarity":"COSINE"}'))
meta("helper_default", lambda db: db.create_vector_index("Doc","v",8))
