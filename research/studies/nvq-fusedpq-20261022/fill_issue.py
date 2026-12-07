#!/usr/bin/env python3
"""fill_issue.py [LOGDIR]: ISSUE-DRAFT.md = ISSUE-DRAFT.template.md with {{TABLES}} replaced by the output of sift_table.py."""
import os, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
t = subprocess.check_output([sys.executable, os.path.join(here, "sift_table.py")] + sys.argv[1:]).decode()
open(os.path.join(here, "ISSUE-DRAFT.md"), "w").write(open(os.path.join(here, "ISSUE-DRAFT.template.md")).read().replace("{{TABLES}}", t))
print(t)
