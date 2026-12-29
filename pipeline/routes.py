#!/usr/bin/env python3
"""Drive times between all places, from OSRM (OpenStreetMap). Run only when places.json or waypoints.json change.
Writes spots.json (places with drive minutes and the road points on the way) and routes.json (all pairs, minutes).
OSRM knows no snow, ice or closures, so these are dry-road times."""
import json, urllib.request
from pathlib import Path
H = Path(__file__).resolve().parent; S, W = (json.loads((H / f).read_text()) for f in ("places.json", "waypoints.json")); P = W + S
def get(u): return json.load(urllib.request.urlopen(urllib.request.Request("https://router.project-osrm.org/" + u, headers={"User-Agent": "aurora-spot-planner/1.0"}), timeout=60))
d = get("table/v1/driving/" + ";".join(f"{p['lon']},{p['lat']}" for p in P) + "?annotations=duration")
assert d["code"] == "Ok" and all(None not in r for r in d["durations"])
for p, s in zip(P, d["sources"]):
    if s["distance"] > 200: print("CHECK", p["name"], "is", round(s["distance"]), "m from a road")
M = {a["id"]: {b["id"]: round(x/60) for b, x in zip(P, r)} for a, r in zip(P, d["durations"])}; T = M["tromso"]
for s in S:
    s["drive"] = T[s["id"]]
    s["via"] = sorted((p["id"] for p in P if p["id"] not in ("tromso", s["id"]) and T[p["id"]] > 0 and T[p["id"]] + M[p["id"]][s["id"]] <= s["drive"] + 3), key=T.get)
    print(s["name"], s["drive"], s["via"])
(H / "spots.json").write_text(json.dumps(S, ensure_ascii=False, indent=1)); (H / "routes.json").write_text(json.dumps(M))
