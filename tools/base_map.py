#!/usr/bin/env python3
"""Builds site/base.json (coast, lakes, roads, borders) and site/poi.json (parking, toilets, fuel, viewpoints) from Overture Maps files.
Run by hand, only to renew the map. Usage: base_map.py <folder with water, segment, inf2, place, division_boundary .parquet>
Needs pyarrow and shapely. Data: OpenStreetMap contributors and Overture Maps Foundation, ODbL and CDLA."""
import json, sys
from pathlib import Path
import pyarrow.parquet as pq
import shapely.wkb as wkb
from shapely.geometry import box, LineString, MultiLineString
from shapely.ops import unary_union, linemerge
D, S = Path(sys.argv[1]), Path(__file__).resolve().parent.parent / "site"
B = box(16.6, 68.15, 23.9, 70.35)
T = lambda n, c=None: pq.read_table(D / f"{n}.parquet", columns=c).to_pylist()
parts = lambda g: list(getattr(g, "geoms", [g]))
def flat(cs): return [round(v, 4) for c in cs for v in c[:2]]
def lines(g, tol):
    out = []
    for l in parts(g):
        if l.geom_type == "LineString" and len(l.coords) > 1: out.append(flat(l.simplify(tol).coords))
    return out
w = T("water", ["geometry", "subtype"])
sea = unary_union([wkb.loads(r["geometry"]).intersection(B) for r in w if r["subtype"] == "ocean" and len(r["geometry"]) > 60])
def rings(g, tol, amin):
    o = []
    for p in parts(g.simplify(tol)):
        if p.geom_type == "Polygon" and p.area > amin: o.append([flat(p.exterior.coords), *[flat(i.coords) for i in p.interiors if box(*i.bounds).area > amin]])
    return o
land = rings(B.difference(sea), .0012, 1.5e-5)
lake = []
for r in w:
    if r["subtype"] in ("lake", "water", "reservoir", "river") and len(r["geometry"]) > 400:
        g = wkb.loads(r["geometry"])
        if g.geom_type in ("Polygon", "MultiPolygon") and g.area > 1.2e-4: lake += rings(g.intersection(B), .0012, 1e-4)
road = {}
for r in T("segment", ["geometry", "subtype", "class"]):
    k = {"trunk": "a", "motorway": "a", "primary": "a", "secondary": "b", "tertiary": "b", "unclassified": "c"}.get(r["class"])
    if r["subtype"] == "road" and k: road.setdefault(k, []).append(wkb.loads(r["geometry"]).intersection(B))
def merged(v):
    m = linemerge([l for g in v for l in parts(g) if l.geom_type == "LineString" and len(l.coords) > 1]); return m
road = {k: lines(merged(v), {"a": .0006, "b": .0008, "c": .001}[k]) for k, v in road.items()}
border = [l for r in T("division_boundary") if r["subtype"] == "country" and r["class"] == "land" for l in lines(wkb.loads(r["geometry"]).intersection(B), .002)]
json.dump({"land": land, "lake": lake, "road": road, "border": border}, open(S / "base.json", "w"), separators=(",", ":"))
poi = {"parking": [], "toilets": [], "fuel": [], "view": []}
KEY = {"parking": "parking", "toilets": "toilets", "viewpoint": "view"}
for r in T("inf2"):
    k = KEY.get(r["class"]); t = dict(r["source_tags"] or [])
    if not k or t.get("access") in ("private", "no", "permit", "customers") or t.get("parking") in ("underground", "garage_boxes", "multi-storey", "street_side", "lane"): continue
    c = wkb.loads(r["geometry"]).representative_point()
    if not B.contains(c): continue
    note = {"layby": "lay-by"}.get(t.get("parking"), "") if k == "parking" else "; ".join(x for x in (t.get("opening_hours"), "summer only" if t.get("seasonal") == "summer" else None) if x)
    poi[k].append([round(c.y, 5), round(c.x, 5), (r["names"] or {}).get("primary") or "", note])
seen = []
for r in T("place"):
    if r["basic_category"] in ("gas_station", "fueling_station") and r["confidence"] >= .6 and r["operating_status"] != "permanently_closed":
        c = wkb.loads(r["geometry"]); n = (r["names"] or {}).get("primary") or ""
        if not B.contains(c) or any(abs(c.y - a) < .0009 and abs(c.x - b) < .0025 for a, b in seen): continue
        seen.append((c.y, c.x)); poi["fuel"].append([round(c.y, 5), round(c.x, 5), n, ""])
json.dump(poi, open(S / "poi.json", "w"), ensure_ascii=False, separators=(",", ":"))
print({k: len(v) for k, v in poi.items()}, "land", len(land), "lake", len(lake), {k: len(v) for k, v in road.items()}, "border", len(border))
