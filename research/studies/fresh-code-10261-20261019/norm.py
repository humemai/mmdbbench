# REMOVE WHEN: the #10261 column-constraint probe is filed upstream and closed.
# REMOVE WHEN: the #10261 column-constraint probe is filed upstream and closed.
import sys,re
for l in open(sys.argv[1]):
    m=re.match(r"^\d{4}-\d\d-\d\d .*?\](?:.*?)((?:CELL|BATCH|EXTRA) .*)$",l)
    if m and not l.startswith(("CELL","BATCH","EXTRA")): l=m.group(1)+"\n"
    print(l,end="")
