import sys, tempfile, pathlib
sys.path.insert(0, '.')
import test_stage_generator_2611 as T
with tempfile.TemporaryDirectory() as d:
    lines = T.drafts_sha256(pathlib.Path(d))
open(T.SHA_LIST, 'w').write('\n'.join(lines) + '\n')
print(len(lines), 'lines')
