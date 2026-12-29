#!/bin/bash
# One data run. Writes plan.json and the four maps into the folder given as $1.
set -u; H="$(cd "$(dirname "$0")" && pwd)"; O="$1"; mkdir -p "$O"
python3 "$H/collect.py" "$O/plan.json" & A=$!; python3 "$H/maps.py" "$O"; wait $A || exit 1
python3 - "$O/plan.json" <<'P'
import json, sys
p = json.load(open(sys.argv[1])); n = sum(s["gaps"] is not None for s in p["spots"])
assert len(p["spots"]) >= 15 and p["kp"], "plan is incomplete"
print("plan", p["date"], len(p["spots"]), "places,", n, "with gap chance")
P
