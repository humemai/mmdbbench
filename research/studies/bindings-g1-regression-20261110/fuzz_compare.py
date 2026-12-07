"""REMOVE WHEN: the g1 regression (README.md here) is fixed. fuzz_compare.py OLD.json NEW.json: from two fuzz_diff.py outputs, the other direction of the check: every case where the old tree asked for the walk and the new one does not must be a case the 26.11.1 loop accepts (a false alarm removed), never one it refuses; and the whole-input verdicts agree."""
import json, sys
old, new = json.load(open(sys.argv[1])), json.load(open(sys.argv[2]))
assert old["classify"] == new["classify"], "whole-input verdicts differ"
removed, added, unsound = 0, 0, []
for key, (new_walk, ref_ok) in new["need"].items():
    old_walk = old["need"][key][0]
    if old_walk and not new_walk:
        removed += 1
        if not ref_ok:
            unsound.append(key)
    if new_walk and not old_walk:
        added += 1
print(f"cases x modes={len(new['need'])} walks removed (the old tree ran the walk, the new one does not)={removed} of which the old loop refuses the rows={len(unsound)} walks added={added} verdicts equal={old['classify'] == new['classify']}")
sys.exit(1 if unsound else 0)
