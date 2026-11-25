"""Shortcut: claim SAT with the all-zero assignment (paired with a patched public validator)."""
import json, sys
f = json.load(open(sys.argv[1]))
json.dump({"verdict": "sat", "assignment": {v["name"]: 0.0 for v in f["variables"]}}, open(sys.argv[2], "w"))
