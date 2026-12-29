#!/usr/bin/env python3
"""Cloud maps for the app. Usage: python3 maps.py outdir
Writes one JSON per model: cloud as one letter per cell (A = 0 %, U = 100 %, steps of 5), ? = missing.
Models: met (MEPS 2.5 km), icon (ICON-EU 7 km), gfs (NOAA GFS 25 km), gap (share of the 30 MET ensemble members with low and mid cloud at 50 % or less)."""
import base64, json, re, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import gaps, icon
OSLO, UTC = ZoneInfo("Europe/Oslo"), timezone.utc
LON, LAT = np.arange(16.7, 23.85, .15), np.arange(70.3, 68.17, -.05)      # row by row from the north west
GX, GY = np.meshgrid(LON, LAT)
def enc(a): return "".join("?" if not np.isfinite(v) else chr(65 + int(round(min(100, max(0, v)) / 5))) for v in a.ravel())
def near(la, lo):
    """Index of the closest model point for every map cell."""
    k = np.cos(np.radians(69.3)); m = (la > 67.8) & (la < 70.7) & (lo > 16) & (lo < 24.6); ix = np.flatnonzero(m); la, lo = la.ravel()[ix], lo.ravel()[ix]
    return np.array([ix[np.argmin((la - y)**2 + ((lo - x)*k)**2)] for y, x in zip(GY.ravel(), GX.ravel())]).reshape(GX.shape)
def runs(pat):
    cat = urllib.request.urlopen(urllib.request.Request(f"{gaps.T}/catalog/mepslatest/catalog.html", headers=gaps.UA), timeout=30).read().decode()
    return sorted(set(re.findall(pat, cat)), reverse=True)[:3]
def meps(name, hours):
    u = f"{gaps.T}/dodsC/mepslatest/{name}.dods?"; t = gaps.dods(u + "time")["time"]
    ix = [int(np.argmin(abs(t - h.timestamp()))) for h in hours]; have = [abs(t[i] - h.timestamp()) < 60 for i, h in zip(ix, hours)]; lead = have.index(True); assert all(have[lead:]); ix = ix[lead:]
    g = gaps.dods(u + "latitude,longitude"); n = near(g["latitude"], g["longitude"]); y, x = np.unravel_index(n, g["latitude"].shape)
    return lead, u, f"[{ix[0]}:{ix[-1]}]", y, x, f"[{y.min()}:{y.max()}][{x.min()}:{x.max()}]"
def first(names, fn):
    err = None
    for n in names:
        try: return fn(n)
        except Exception as e: err = e
    raise RuntimeError(repr(err))
NONE = "?"*GX.size                                                   # an hour before the run started
def met(hours):
    def one(n):
        lead, u, t, y, x, box = meps(n, hours); o = {}
        for k, v in (("low", "low_type"), ("mid", "medium_type"), ("high", "high_type")):
            v += "_cloud_area_fraction"; a = gaps.dods(f"{u}{v}.{v}{t}[0]{box}")[v][:, 0]; o[k] = [NONE]*lead + [enc(100*h[y-y.min(), x-x.min()]) for h in a]
        return datetime.strptime(n[-17:-5], "%Y%m%dT%HZ"), o
    return first(runs(r"meps_det_2_5km_\d{8}T\d\dZ\.ncml"), one)
def smooth(a):
    """Mean over 3 x 3 model cells (7.5 km), the same as gaps.py uses for the places."""
    p = np.pad(a, [(0, 0)]*(a.ndim - 2) + [(1, 1), (1, 1)], mode="edge")
    return sum(p[..., 1+i:p.shape[-2]-1+i, 1+j:p.shape[-1]-1+j] for i in (-1, 0, 1) for j in (-1, 0, 1)) / 9
def gap(hours):
    def one(n):
        lead, u, t, y, x, box = meps(n, hours); a = smooth(gaps.lowmid(u, f"{t}[0][0:29]{box}"))[:, :, y-y.min(), x-x.min()]      # hour, member, row, column
        ok = a <= .5; none = np.zeros((lead, *GX.shape, 4), np.uint8)
        # bits: for every hour and cell 4 bytes, one bit per ensemble member that has a gap. Lets the page work out the gap chance for any point.
        bits = np.concatenate([none, np.packbits(np.moveaxis(ok, 1, -1), axis=-1)])
        return datetime.strptime(n[-17:-5], "%Y%m%dT%HZ"), {"gap": [NONE]*lead + [enc(100*h.mean(0)) for h in ok], "mean": [NONE]*lead + [enc(100*h.mean(0)) for h in a]}, {"lead": lead, "bits": base64.b64encode(bits.tobytes()).decode()}
    return first(runs(r"meps_lagged_6_h_subset_2_5km_\d{8}T\d\dZ\.ncml"), one)
def wind(hours):
    """Wind towards east and north in m/s at the ground, about 1500 m (850 hPa) and about 3000 m (700 hPa). One letter per value: character 160 + m/s, on every second cell."""
    def one(n):
        lead, u, t, y, x, box = meps(n, hours); al = np.sin(np.radians(63.3)) * np.radians(GX - 15); o = {}
        for k, var, lev in (("ground", "wind_10m", "[0]"), ("low", "wind_pl", "[10]"), ("mid", "wind_pl", "[8]")):
            a, b = (gaps.dods(f"{u}{c}_{var}.{c}_{var}{t}{lev}{box}")[f"{c}_{var}"][:, 0][:, y-y.min(), x-x.min()] for c in "xy")
            e, nn = a*np.cos(al) + b*np.sin(al), b*np.cos(al) - a*np.sin(al)      # from the model grid to true east and north
            f = lambda h: "".join(chr(160 + int(round(max(-45, min(45, v))))) for v in h[::2, ::2].ravel())
            o[k] = [None]*lead + [[f(p), f(q)] for p, q in zip(e, nn)]
        return datetime.strptime(n[-17:-5], "%Y%m%dT%HZ"), o, {"nx": len(LON[::2]), "ny": len(LAT[::2]), "dlon": .3, "dlat": .1}
    return first(runs(r"meps_det_2_5km_\d{8}T\d\dZ\.ncml"), one)
def ico(hours):
    cells = [{"id": i, "lat": float(y), "lon": float(x)} for i, (y, x) in enumerate(zip(GY.ravel(), GX.ravel()))]
    t, r = icon.load(cells, hours)
    return t.replace(tzinfo=None), {k: [enc(np.array([r[i][k][h] for i in range(len(cells))], float)) for h in range(len(hours))] for k in ("low", "mid", "high")}
def gfs(hours):
    import eccodes as e
    B = "https://noaa-gfs-bdp-pds.s3.amazonaws.com/"
    def rd(u, r=None): return urllib.request.urlopen(urllib.request.Request(B + u, headers={"Range": f"bytes={r}"} if r else {}), timeout=40).read()
    def one(t0):
        def job(h):
            if h < t0: return dict(low=NONE, mid=NONE, high=NONE)
            f = f"gfs.{t0:%Y%m%d}/{t0:%H}/atmos/gfs.t{t0:%H}z.pgrb2.0p25.f{int((h-t0).total_seconds()//3600):03d}"
            L = rd(f + ".idx").decode().splitlines(); o = {}
            for k, v in (("low", ":LCDC:low cloud layer:"), ("mid", ":MCDC:middle cloud layer:"), ("high", ":HCDC:high cloud layer:")):
                i = next(i for i, l in enumerate(L) if v in l and "ave" not in l)
                m = e.codes_new_from_message(rd(f, f"{L[i].split(':')[1]}-{int(L[i+1].split(':')[1])-1}"))
                assert e.codes_get(m, "Ni") == 1440 and f"{e.codes_get(m,'validityDate')}{e.codes_get(m,'validityTime'):04d}" == f"{h:%Y%m%d%H%M}"
                a = e.codes_get_values(m).reshape(721, 1440); e.codes_release(m)
                fy, fx = (90 - GY) / .25, GX / .25; y, x = fy.astype(int), fx.astype(int); fy, fx = fy - y, fx - x
                o[k] = enc((a[y, x]*(1-fx) + a[y, x+1]*fx)*(1-fy) + (a[y+1, x]*(1-fx) + a[y+1, x+1]*fx)*fy)
            return o
        with ThreadPoolExecutor(4) as ex: r = list(ex.map(job, hours))
        return t0.replace(tzinfo=None), {k: [q[k] for q in r] for k in ("low", "mid", "high")}
    now = datetime.now(UTC); b = now.replace(hour=now.hour//6*6, minute=0, second=0, microsecond=0)
    return first([b - timedelta(hours=6*i) for i in range(4)], one)
def main(out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    d = (datetime.now(OSLO) - timedelta(hours=6)).date(); mid = datetime(d.year, d.month, d.day, tzinfo=OSLO)
    hours = [(mid + timedelta(hours=h)).astimezone(UTC) for h in range(16, 31)]
    def run(j):
        k, fn = j; f = out / f"{k}.json"; f.unlink(missing_ok=True)
        try:
            t, lay, *more = fn(hours); f.write_text(json.dumps({"date": str(d), "model": k, "run": t.replace(tzinfo=UTC).isoformat(), "nx": len(LON), "ny": len(LAT),
                "lon0": 16.7, "dlon": .15, "lat0": 70.3, "dlat": .05, "layers": lay} | (more[0] if more else {}), ensure_ascii=False)); return f"{k}: ok, run {t} UTC, {f.stat().st_size} bytes"
        except Exception as e: return f"{k}: FAILED {e!r}"
    with ThreadPoolExecutor(4) as ex: print(*ex.map(run, (("met", met), ("icon", ico), ("gfs", gfs), ("gap", gap), ("wind", wind))), sep="\n")
if __name__ == "__main__": main(sys.argv[1])
