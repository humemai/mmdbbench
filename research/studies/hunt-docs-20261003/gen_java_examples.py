#!/usr/bin/env python3
"""Copy Java code blocks of the docs pages verbatim into compilable wrapper files (one method per block)."""
import json, re
blocks = [json.loads(l) for l in open('blocks.jsonl')]
def block(page, line):
    for b in blocks:
        if b['page'] == page and b['line'] == line and b['lang'] == 'java':
            return b['body']
    raise KeyError((page, line))
def method(name, page, line, extra_params=''):
    body = block(page, line)
    return '  // %s, code block starting at line %d\n  void %s(Database db, Database database%s) throws Exception {\n%s\n  }\n' % (page.split('/')[-1], line, name, extra_params, '\n'.join('    ' + l if l.strip() else l for l in body.split('\n')))
HEAD = 'import com.arcadedb.*;\nimport com.arcadedb.database.*;\nimport com.arcadedb.database.Record;\nimport com.arcadedb.database.async.*;\nimport com.arcadedb.graph.*;\nimport com.arcadedb.schema.*;\nimport com.arcadedb.query.sql.executor.*;\nimport java.util.*;\n\n'
def write(cls, comment, methods):
    open('repro/%s.java' % cls, 'w', encoding='utf-8').write(HEAD + '// ' + comment + '\npublic class %s {\n' % cls + '\n'.join(methods) + '}\n')
write('JavaRefDatabaseExamples', 'java-ref-database.adoc: four examples copied from the page, one method each; javac output is the result.', [
 method('asyncQuery', 'reference/java-api/java-ref-database.adoc', 195),
 method('iterateBucket', 'reference/java-api/java-ref-database.adoc', 636),
 method('lookupByRid', 'reference/java-api/java-ref-database.adoc', 755),
 method('transactionScope', 'reference/java-api/java-ref-database.adoc', 1079),
])
write('EmbeddedDocExamples', 'java-embeddeddoc.adoc: three of the four examples copied from the page, one method each (the fourth is in the next file); javac output is the result.', [
 method('example1', 'reference/java-api/java-embeddeddoc.adoc', 26),
 method('example2', 'reference/java-api/java-embeddeddoc.adoc', 65),
 method('example4', 'reference/java-api/java-embeddeddoc.adoc', 107),
])
write('EmbeddedDocSyntax', 'java-embeddeddoc.adoc: the third example copied from the page; javac output is the result.', [
 method('example3', 'reference/java-api/java-embeddeddoc.adoc', 83),
])
write('PolicyExample', 'policy.adoc: the credentials validator example copied from the page; javac output is the result.', [
 method('validator', 'how-to/operations/policy.adoc', 11, ', Object server'),
])
