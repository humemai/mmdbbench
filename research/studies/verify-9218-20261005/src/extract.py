import json, re, sys, hashlib
# usage: extract.py issue.json out.java  -- writes the first ```java block of the issue body
body = json.load(open(sys.argv[1]))["body"]
m = re.search(r"```java\r?\n(.*?)```", body, re.S)
code = m.group(1)
open(sys.argv[2], "w", newline="").write(code)
print(sys.argv[2], len(code), hashlib.sha256(code.encode()).hexdigest()[:16], "CR" if "\r" in code else "noCR")
