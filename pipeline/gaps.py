#!/usr/bin/env python3
"""Chance of a gap in the cloud, from MET Norway's 30-member MEPS ensemble (2.5 km).
High cloud is ignored, because aurora shows through it: only low and mid cloud count."""
import re, urllib.request
from datetime import datetime, timezone
import numpy as np
T = "https://thredds.met.no/thredds"
UA = {"User-Agent": "aurora-spot-planner/1.0"}

def dods(url):
    """Read an OPeNDAP answer made only of plain 32 or 64 bit arrays."""
    raw = urllib.request.urlopen(urllib.request.Request(url.replace("[", "%5B").replace("]", "%5D"), headers=UA), timeout=90).read()
    head, body = raw.split(b"Data:\n", 1); out, p = {}, 0
    for typ, name, dims in re.findall(r"(Float32|Float64)\s+(\w+)((?:\[[^\]]*\])+);", head.decode()):
        shape = [int(n) for n in re.findall(r"=\s*(\d+)\]", dims)]
        n = int(np.prod(shape)); assert int.from_bytes(body[p:p+4], "big") == n
        kind = ">f4" if typ == "Float32" else ">f8"
        out[name] = np.frombuffer(body, kind, n, p + 8).reshape(shape); p += 8 + n * int(kind[-1])
    return out

def lowmid(u, box):
    a, b = (dods(f"{u}{v}.{v}{box}")[v][:, 0] for v in ("low_type_cloud_area_fraction", "medium_type_cloud_area_fraction"))
    return np.maximum(a, b)

def load(spots, hours):
    """hours: list of UTC datetimes. Returns run name and {spot id: array[hour, member] of the thicker of low and mid cloud, 0..1}."""
    cat = urllib.request.urlopen(urllib.request.Request(f"{T}/catalog/mepslatest/catalog.html", headers=UA), timeout=30).read().decode()
    runs = sorted(set(re.findall(r"meps_lagged_6_h_subset_2_5km_\d{8}T\d\dZ\.ncml", cat)), reverse=True)
    err = None
    for run in runs[:3]:
        try:
            u = f"{T}/dodsC/mepslatest/{run}.dods?"
            t = dods(u + "time")["time"]
            ix = [int(np.argmin(abs(t - h.timestamp()))) for h in hours]
            # Hours before this run started are left empty (NaN), so a late run is still used.
            have = [abs(t[i] - h.timestamp()) < 60 for i, h in zip(ix, hours)]; lead = have.index(True); assert all(have[lead:]), "hours missing"; ix = ix[lead:]
            g = dods(u + "latitude,longitude"); la, lo = g["latitude"], g["longitude"]
            at = {s["id"]: np.unravel_index(np.argmin((la - s["lat"])**2 + ((lo - s["lon"]) * np.cos(np.radians(s["lat"])))**2), la.shape) for s in spots}
            y0, y1 = min(a[0] for a in at.values()) - 1, max(a[0] for a in at.values()) + 1
            x0, x1 = min(a[1] for a in at.values()) - 1, max(a[1] for a in at.values()) + 1
            c = lowmid(u, f"[{ix[0]}:{ix[-1]}][0][0:29][{y0}:{y1}][{x0}:{x1}]"); c = np.concatenate([np.full((lead, *c.shape[1:]), np.nan), c])
            # Mean over the 3 x 3 cells (7.5 km) round each place: one clear cell is not a usable gap.
            return run, {k: c[:, :, y-y0-1:y-y0+2, x-x0-1:x-x0+2].mean(axis=(2, 3)) for k, (y, x) in at.items()}
        except Exception as e: err = e
    raise RuntimeError(f"no usable ensemble run: {err}")

def chance(c, a, b, limit=0.5, need=1):
    """Percent of members with `need` hours in a row (need+1 hourly values) at or under `limit` cloud, hour index a..b."""
    ok = c[a:b+1] <= limit
    if len(ok) < need + 1 or np.isnan(c[a:b+1]).any(): return None
    return round(100 * float(np.any([ok[i:i+need+1].all(axis=0) for i in range(len(ok) - need)], axis=0).mean()))
