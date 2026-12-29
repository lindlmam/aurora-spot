"""Low, mid and high cloud from DWD's ICON-EU model (about 7 km). Needs: pip install eccodes"""
import re, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import numpy as np
B = "https://opendata.dwd.de/weather/nwp/v1/m/icon-eu/p"
UA = {"User-Agent": "aurora-spot-planner/1.0"}
def raw(u): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40).read()
def names(u): return re.findall(r'href="([^".?/][^"/]*)/?"', raw(u).decode())
def grid(u):
    import eccodes as e
    h = e.codes_new_from_message(raw(u))
    try: return e.codes_get_values(h), datetime.strptime(f"{e.codes_get(h,'validityDate')}{e.codes_get(h,'validityTime'):04d}", "%Y%m%d%H%M").replace(tzinfo=timezone.utc)
    finally: e.codes_release(h)
def load(spots, hours):
    """Returns run time (UTC) and {spot id: {low, mid, high: [percent per hour]}}."""
    err = None
    for run in sorted(names(f"{B}/CLCH/r/"), reverse=True)[:3]:
        t0 = datetime.strptime(run.replace("%3A", ":"), "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
        try:
            la, lo = (grid(f"{B}/{k}/r/{run}/s/PT000H00M.grib2")[0] for k in ("CLAT", "CLON"))
            at = {s["id"]: int(np.argmin((la - s["lat"])**2 + ((lo - s["lon"]) * np.cos(np.radians(s["lat"])))**2)) for s in spots}
            jobs = [(k, v, h) for k, v in (("low", "CLCL"), ("mid", "CLCM"), ("high", "CLCH")) for h in hours]
            def one(j):
                n = int((j[2] - t0).total_seconds() // 3600)
                if n < 0: return None                      # before this run started
                g, valid = grid(f"{B}/{j[1]}/r/{run}/s/PT{n:03d}H00M.grib2"); assert valid == j[2], (valid, j[2])
                return {k: float(g[i]) for k, i in at.items()}
            with ThreadPoolExecutor(4) as ex: res = list(ex.map(one, jobs))
            return t0, {k: {l: [None if r is None else round(r[k]) for (l2, _, _), r in zip(jobs, res) if l2 == l] for l in ("low", "mid", "high")} for k in at}
        except Exception as e: err = e
    raise RuntimeError(f"no usable ICON run: {err!r}")
