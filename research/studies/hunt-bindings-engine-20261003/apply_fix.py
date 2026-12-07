"""apply_fix.py N: applies the proposed change for draft N to the pristine tree in ~/build-scratch/wt-fix-hbe (engine at cecb369df9)."""
import os, sys
W = os.path.expanduser("~/build-scratch/wt-fix-hbe/engine/src/main/java/com/arcadedb/")

def edit(rel, fn):
    p = W + rel
    s = open(p).read()
    t = fn(s)
    assert s != t, rel
    open(p, "w").write(t)

def d3(s):
    old = "Instant.ofEpochSecond(TimeUnit.MICROSECONDS.toSeconds(convertedTimestamp),"
    assert s.count(old) == 3
    return s.replace(old, "Instant.ofEpochSecond(Math.floorDiv(convertedTimestamp, 1_000_000L),")

def d9_serializer(s):
    s = s.replace("import com.arcadedb.exception.ConfigurationException;", "import com.arcadedb.exception.ConfigurationException;\nimport com.arcadedb.exception.DatabaseIsClosedException;")
    pats = [
        '    } catch (Exception e) {\n      LogManager.instance().log(this, Level.WARNING, "Possible corrupted record %s, returning %d names read so far", e, rid,',
        '    } catch (Exception e) {\n      if (strict)\n        throw e instanceof SerializationException serializationException ?',
        '    } catch (Exception e) {\n      LogManager.instance().log(this, Level.SEVERE, "Possible corrupted record %s", e, rid);\n    }\n\n    return false;',
        '    } catch (Exception e) {\n      LogManager.instance().log(this, Level.SEVERE, "Possible corrupted record %s", e, rid);\n      return found ? null : absentValue;',
    ]
    for p in pats:
        assert s.count(p) == 1, p
        s = s.replace(p, '    } catch (final DatabaseIsClosedException e) {\n      throw e;\n' + p)
    return s

def d9_document(s):
    s = s.replace("import com.arcadedb.exception.DatabaseOperationException;", "import com.arcadedb.exception.DatabaseIsClosedException;\nimport com.arcadedb.exception.DatabaseOperationException;")
    for p in ['    } catch (Exception e) {\n      LogManager.instance().log(this, Level.SEVERE, "Error on loading property \'%s\' from record %s", e, propertyName, rid);\n      return null;',
              '    } catch (Exception e) {\n      // deserializeProperty() ALREADY CATCHES EVERYTHING ITSELF']:
        assert s.count(p) == 1, p
        s = s.replace(p, '    } catch (final DatabaseIsClosedException e) {\n      throw e;\n' + p)
    return s

def d13(s):
    old_out = '''    final RID cachedRID = outChunkRIDCache.get(key);
    if (cachedRID != null)
      return (EdgeSegment) database.lookupByRID(cachedRID, true);

    final RID headChunk = vertex.getOutEdgesHeadChunk();
    if (headChunk != null) {
      outChunkRIDCache.put(key, headChunk);
      return (EdgeSegment) database.lookupByRID(headChunk, true);
    }

    // Create with our custom initial size'''
    new_out = '''    final RID cachedRID = outChunkRIDCache.get(key);
    if (cachedRID != null) {
      try {
        return (EdgeSegment) database.lookupByRID(cachedRID, true);
      } catch (final RecordNotFoundException e) {
        outChunkRIDCache.remove(key); // the segment was created in a transaction that was rolled back
      }
    }

    final RID headChunk = vertex.getOutEdgesHeadChunk();
    if (headChunk != null) {
      outChunkRIDCache.put(key, headChunk);
      return (EdgeSegment) database.lookupByRID(headChunk, true);
    }

    // Create with our custom initial size'''
    assert s.count(old_out) == 1
    s = s.replace(old_out, new_out)
    old_in = '''    final RID cachedRID = inChunkRIDCache.get(key);
    if (cachedRID != null)
      return (EdgeSegment) database.lookupByRID(cachedRID, true);

    final RID headChunk = vertex.getInEdgesHeadChunk();
    if (headChunk != null) {
      inChunkRIDCache.put(key, headChunk);
      return (EdgeSegment) database.lookupByRID(headChunk, true);
    }

    final MutableEdgeSegment chunk = new MutableEdgeSegment(database, edgeListInitialSize);'''
    new_in = '''    final RID cachedRID = inChunkRIDCache.get(key);
    if (cachedRID != null) {
      try {
        return (EdgeSegment) database.lookupByRID(cachedRID, true);
      } catch (final RecordNotFoundException e) {
        inChunkRIDCache.remove(key); // the segment was created in a transaction that was rolled back
      }
    }

    final RID headChunk = vertex.getInEdgesHeadChunk();
    if (headChunk != null) {
      inChunkRIDCache.put(key, headChunk);
      return (EdgeSegment) database.lookupByRID(headChunk, true);
    }

    final MutableEdgeSegment chunk = new MutableEdgeSegment(database, edgeListInitialSize);'''
    assert s.count(old_in) == 1
    return s.replace(old_in, new_in)

def d14(s):
    old = '''        backoffBeforeRetry(attempt);
      }
    }
  }
'''
    new = '''        backoffBeforeRetry(attempt);
      } catch (final RuntimeException e) {
        if (database.isTransactionActive())
          database.rollback();
        throw e;
      }
    }
  }
'''
    assert s.count(old) == 1
    return s.replace(old, new)

def d16(s):
    old = '''      if (targetClass.equals(String.class))
        return value.toString();
      else if (value instanceof Binary binary'''
    new = '''      if (targetClass.equals(String.class)) {
        if (value instanceof byte[])
          throw new IllegalArgumentException("A byte[] cannot be converted to a STRING; use a BINARY property or decode the bytes first");
        return value.toString();
      } else if (value instanceof Binary binary'''
    assert s.count(old) == 1
    return s.replace(old, new)

def d19(s):
    old = '''  public LocalProperty createProperty(final String propertyName, final Type propertyType, final String ofType) {
    checkForSchemaMutation();
'''
    new = '''  public LocalProperty createProperty(final String propertyName, final Type propertyType, final String ofType) {
    checkForSchemaMutation();

    if (propertyType == null)
      throw new SchemaException("Cannot create the property '" + propertyName + "' in type '" + name + "' because its type is not known");
'''
    assert s.count(old) == 1
    return s.replace(old, new)

def d20(s):
    old = '''      object = 0;
    array.add(object);'''
    assert s.count(old) == 1
    return s.replace(old, '''      object = null;
    array.add(object);''')

def d22(s):
    old = '''      case Class<?> clazz -> new JsonPrimitive(clazz.getName());
      default -> new JsonPrimitive(object.toString());'''
    new = '''      case Class<?> clazz -> new JsonPrimitive(clazz.getName());
      case Object o when o.getClass().isArray() -> {
        final JSONArray array = new JSONArray();
        for (int i = 0, length = Array.getLength(o); i < length; i++) {
          final Object element = Array.get(o, i);
          if (element instanceof Number num)
            array.put(num);
          else
            array.put(element);
        }
        yield array.getInternal();
      }
      default -> new JsonPrimitive(object.toString());'''
    assert s.count(old) == 1
    return s.replace(old, new)

def d8(s):
    old1 = "localDate.atStartOfDay(ZoneId.systemDefault()).toInstant().toEpochMilli()"
    assert s.count(old1) == 2
    return s.replace(old1, "localDate.atStartOfDay(ZoneOffset.UTC).toInstant().toEpochMilli()")

FIXES = {
    "3": [("utility/DateUtils.java", d3)],
    "9": [("serializer/BinarySerializer.java", d9_serializer), ("database/ImmutableDocument.java", d9_document)],
    "13": [("graph/GraphBatch.java", d13)],
    "14": [("graph/GraphBatch.java", d14)],
    "16": [("schema/Type.java", d16)],
    "19": [("schema/LocalDocumentType.java", d19)],
    "20": [("serializer/json/JSONArray.java", d20)],
    "22": [("serializer/json/JSONObject.java", d22)],
    "8": [("serializer/json/JSONObject.java", d8)],
}
for rel, fn in FIXES[sys.argv[1]]:
    edit(rel, fn)
print("applied", sys.argv[1])
