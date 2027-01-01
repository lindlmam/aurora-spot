#!/usr/bin/env python3
"""Collect tonight's forecast for every spot and write a draft plan as JSON.
Usage: python3 collect.py out.json     Runs in GitHub Actions, see .github/workflows/update.yml
Every number comes from a live request. A source that fails is listed as failed, never filled in."""
import json, math, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from zoneinfo import ZoneInfo
sys.path.insert(0, str(Path(__file__).resolve().parent))
import gaps, icon, roads

OSLO, UTC = ZoneInfo("Europe/Oslo"), timezone.utc
HERE = Path(__file__).resolve().parent
UA = {"User-Agent": "aurora-spot-planner/1.0"}
START, NORMAL_END, LAST = 19, 25, 28          # working night: 19:00, 01:00, 04:00 as hours after midnight
BASE, END = 16, 30                            # hours in the data: 16:00 to 06:00, for private trips too

def get(url, tries=1):
    for n in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code != 429 or n == tries - 1: raise
            time.sleep(12)

def moon(t, lat, lon):
    """Moon altitude (deg) and lit fraction. Low precision, about half a degree."""
    d = (t - datetime(2000, 1, 1, 12, tzinfo=UTC)).total_seconds() / 86400
    r, s, c = math.radians, math.sin, math.cos
    L, M, F = r(218.316 + 13.176396*d), r(134.963 + 13.064993*d), r(93.272 + 13.229350*d)
    D, Ms = r(297.850 + 12.190749*d), r(357.529 + 0.98560028*d)
    lam = L + r(6.289*s(M) + 1.274*s(2*D-M) + 0.658*s(2*D) + 0.214*s(2*M) - 0.186*s(Ms))
    beta = r(5.128*s(F) + 0.281*s(M+F) + 0.278*s(M-F) + 0.173*s(2*D-F))
    e = r(23.439)
    ra = math.atan2(s(lam)*c(e) - math.tan(beta)*s(e), c(lam))
    dec = math.asin(s(beta)*c(e) + c(beta)*s(e)*s(lam))
    H = r(280.46062 + 360.98564737*d + lon) - ra
    alt = math.asin(s(r(lat))*s(dec) + c(r(lat))*c(dec)*c(H))
    sun = r(280.460 + 0.9856474*d) + r(1.915*s(Ms) + 0.020*s(2*Ms))
    alt = math.degrees(alt)
    return alt - 0.95*c(math.radians(alt)), (1 - c(beta)*c(lam - sun)) / 2

def space():
    """Measured solar wind from the active satellite at L1, and NOAA's OVATION aurora chance for the next hour."""
    S = "https://services.swpc.noaa.gov/json/"
    ok = lambda f, k: sorted((r["time_tag"][:16], r) for r in get(S + f) if r.get("active") and r.get(k) is not None)
    with ThreadPoolExecutor(3) as ex:
        m, w, o = ex.submit(ok, "rtsw/rtsw_mag_1m.json", "bz_gsm"), ex.submit(ok, "rtsw/rtsw_wind_1m.json", "proton_speed"), ex.submit(get, S + "ovation_aurora_latest.json")
        m, w = m.result(), w.result()
        try: o = o.result(); ov = {"time": o["Forecast Time"], "pct": max(c[2] for c in o["coordinates"] if 18 <= c[0] <= 22 and 68 <= c[1] <= 71)}
        except Exception as e: print("OVATION failed", repr(e), file=sys.stderr); ov = None
    try:
        r = [l.split() for l in urllib.request.urlopen(urllib.request.Request(S.replace("/json/", "/text/") + "aurora-nowcast-hemi-power.txt", headers=UA), timeout=20).read().decode().splitlines() if l[:1] == "2"]
        r = next(x for x in reversed(r) if x[2].isdigit()); hp = {"time": r[1].replace("_", "T") + "Z", "gw": int(r[2])}
    except Exception as e: print("Hemispheric power failed", repr(e), file=sys.stderr); hp = None
    t = m[-1][0]; age = (datetime.now(UTC) - datetime.fromisoformat(t).replace(tzinfo=UTC)).total_seconds() / 60
    if age > 60: raise RuntimeError(f"newest Bz is {age:.0f} min old")
    since = (datetime.fromisoformat(t) - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M"); last = [r for a, r in m if a >= (datetime.fromisoformat(t) - timedelta(minutes=9)).strftime("%Y-%m-%dT%H:%M")]
    lw = w[-1][1]; sp = lw["proton_speed"]; avg = lambda k: round(sum(r[k] for r in last)/len(last), 1)
    def near(a):  # speed, and density averaged over the 4 minutes up to a (None when not measured)
        o = (datetime.fromisoformat(a) - timedelta(minutes=4)).strftime("%Y-%m-%dT%H:%M:%S"); before = [r for b, r in w if b <= a]
        d = [r["proton_density"] for b, r in w if o < b <= a and r.get("proton_density") is not None]
        return (before[-1] if before else lw)["proton_speed"], round(sum(d)/len(d), 2) if d else None
    return {"time": t + "Z", "windTime": w[-1][0] + "Z", "source": m[-1][1]["source"], "bz": avg("bz_gsm"), "bt": avg("bt"), "speed": round(sp), "density": lw.get("proton_density"),
            "eta": round(1.5e6/sp/60), "series": [[a + "Z", r["bz_gsm"], *near(a)] for a, r in m if a >= since][::4], "ovation": ov, "power": hp}

def enlil(hours):
    """Solar wind speed and density at Earth from NOAA's WSA-Enlil model, one value per hour (mean over that hour)."""
    with urllib.request.urlopen(urllib.request.Request("https://services.swpc.noaa.gov/json/enlil_time_series.json", headers=UA), timeout=40) as r:
        made = parsedate_to_datetime(r.headers["Last-Modified"]); rows = json.load(r)
    if datetime.now(UTC) - made > timedelta(hours=36): raise RuntimeError(f"solar wind forecast is from {made}")
    t = [(datetime.fromisoformat(x["time_tag"]).replace(tzinfo=UTC), x) for x in rows]
    def at(h, k):
        v = [x[k] for a, x in t if abs(a - h) <= timedelta(minutes=30) and x.get(k) is not None]
        return round(sum(v)/len(v), 1) if v else None
    out = {"time": made.isoformat(), "speed": [at(h, "v_r") for h in hours], "density": [at(h, "earth_particles_per_cm3") for h in hours], "now": {"speed": at(datetime.now(UTC), "v_r")}}
    if not any(out["speed"]): raise RuntimeError("no values for tonight")
    return out

def cams_for(s, cams):
    """Cameras chosen by hand for a place (covers in cams.json), topped up to 2 sky pictures within 45 km. Without a choice the nearest ones: 4 of the sky and 2 of the road."""
    kind = ("sky", "town", "road"); c = sorted((c for c in cams if s["id"] in c["covers"]), key=lambda c: (kind.index(c["kind"]), c["covers"].index(s["id"])))
    km = lambda c: math.hypot((c["lat"]-s["lat"])*111.2, (c["lon"]-s["lon"])*111.2*math.cos(math.radians(s["lat"])))
    n = sorted((x for x in cams if x.get("lat") is not None and km(x) < 45), key=km); sky = lambda l: [x for x in l if x["kind"] == "sky" and "url" in x]
    if c: return c + [x for x in sky(n) if x not in c][:max(0, 2 - len(sky(c)))]
    return sky(n)[:4] + [x for x in n if x["kind"] == "road"][:2] + [x for x in n if "link" in x][:3]

def camera_check(cams):
    """When each camera last had a new picture. The page shows the pictures straight from their own servers."""
    now = datetime.now(UTC)
    def one(c):
        try:
            with urllib.request.urlopen(urllib.request.Request(c["url"], headers=UA), timeout=20) as r: t = r.headers.get("Last-Modified"); ok = r.headers.get("Content-Type", "").startswith("image")
            t = parsedate_to_datetime(t) if t else None
            return c | {"ok": ok, "time": t and t.isoformat(), "old": bool(t and now - t > timedelta(hours=1.5))}
        except Exception as e: print("camera failed", c["id"], repr(e), file=sys.stderr); return c | {"ok": False, "time": None, "old": False}
    with ThreadPoolExecutor(6) as ex: return list(ex.map(lambda c: c if "link" in c else one(c), cams))   # Cameras with "link" are only linked to: their owner does not allow the pictures here.

def main(out):
    now = datetime.now(OSLO)
    day = (now - timedelta(hours=6)).date()
    midnight = datetime(day.year, day.month, day.day, tzinfo=OSLO)
    hours = [(midnight + timedelta(hours=h)).astimezone(UTC) for h in range(BASE, END + 1)]
    keys = [t.strftime("%Y-%m-%dT%H:00") for t in hours]
    spots = json.loads((HERE / "spots.json").read_text()); way = json.loads((HERE / "waypoints.json").read_text()); tt = json.loads((HERE / "routes.json").read_text())
    for w in way: w["drive"] = tt["tromso"][w["id"]]
    points = spots + way; cams = json.loads((HERE / "cams.json").read_text())
    checks, stamp = [], lambda: datetime.now(OSLO).strftime("%H:%M")

    runs = set()
    def load(s):
        try:
            j = get(f"https://api.met.no/weatherapi/locationforecast/2.0/complete?lat={s['lat']}&lon={s['lon']}")
            by = {x["time"][:16]: x["data"] for x in j["properties"]["timeseries"]}
            g = lambda k: [by[t]["instant"]["details"].get(k) if t in by else None for t in keys]
            s["met"] = {"low": g("cloud_area_fraction_low"), "mid": g("cloud_area_fraction_medium"), "high": g("cloud_area_fraction_high")}
            s["wind"], s["gust"], s["temp"] = g("wind_speed"), g("wind_speed_of_gust"), g("air_temperature")
            s["rain"] = [by[t].get("next_1_hours", {}).get("details", {}).get("precipitation_amount") if t in by else None for t in keys]
            s["fog"] = g("fog_area_fraction")
            runs.add(datetime.fromisoformat(j["properties"]["meta"]["updated_at"].replace("Z", "+00:00")).astimezone(OSLO).strftime("%H:%M"))
            return 1
        except Exception as e:
            print("MET failed", s["id"], e, file=sys.stderr)
            return 0
    with ThreadPoolExecutor(4) as ex: ok = sum(ex.map(load, points))
    checks.append({"source": "MET Norway (Yr) forecast", "time": max(runs) if runs else stamp(), "ok": ok == len(points),
                   "says": f"Loaded for {ok} of {len(points)} places and road points." if ok else "Could not be reached."})

    def extra(name, says, fn):
        try: t, r = fn(); checks.append({"source": name, "time": t, "ok": True, "says": says}); return r
        except Exception as e:
            print(name, "failed", repr(e), file=sys.stderr)
            checks.append({"source": name, "time": stamp(), "ok": False, "says": "Could not be reached."}); return None
    def ico():
        t, r = icon.load(spots, hours); return "run " + t.astimezone(OSLO).strftime("%H:%M"), r
    def ens():
        run, r = gaps.load(spots, hours); t = datetime.strptime(run[-17:-5], "%Y%m%dT%HZ").replace(tzinfo=UTC)
        return "run " + t.astimezone(OSLO).strftime("%H:%M"), r
    with ThreadPoolExecutor(4) as ex:
        f = [ex.submit(extra, *a) for a in (("MET ensemble, 30 forecasts", "Used for the chance of a gap.", ens), ("ICON model, Germany", "Second opinion on cloud.", ico),
             ("Fintraffic road forecast", "Official forecast for Kilpisjärvi to Karesuvanto.", lambda: (stamp(), roads.finland())))]
        E, I, fin = (x.result() for x in f)
    for s in spots:
        if I: s["ICON"] = I[s["id"]]

    kp = None
    try:
        rows = get("https://services.swpc.noaa.gov/products/noaa-planetary-k-index-forecast.json")
        if isinstance(rows[0], list): rows = [dict(zip(rows[0], r)) for r in rows[1:]]
        tab = [(datetime.fromisoformat(r["time_tag"].replace(" ", "T").rstrip("Z")).replace(tzinfo=UTC), float(r["kp"])) for r in rows]
        kp = [next((k for a, k in tab if a <= t < a + timedelta(hours=3)), None) for t in hours]
        checks.append({"source": "NOAA aurora forecast", "time": stamp(), "ok": any(k is not None for k in kp), "says": f"Kp up to {max(k for k in kp if k is not None):.1f} tonight."})
    except Exception as e:
        print("NOAA failed", e, file=sys.stderr)
        checks.append({"source": "NOAA aurora forecast", "time": stamp(), "ok": False, "says": "Could not be reached."})

    try:
        sw = space(); checks.append({"source": "Solar wind satellite, NOAA", "time": datetime.fromisoformat(sw["time"].replace("Z", "+00:00")).astimezone(OSLO).strftime("%H:%M"), "ok": True, "says": f"Measured Bz {sw['bz']} nT, speed {sw['speed']} km/s."})
    except Exception as e:
        print("Solar wind failed", repr(e), file=sys.stderr); sw = None
        checks.append({"source": "Solar wind satellite, NOAA", "time": stamp(), "ok": False, "says": "Could not be reached."})

    try:
        en = enlil(hours); checks.append({"source": "Solar wind forecast, NOAA WSA-Enlil", "time": datetime.fromisoformat(en["time"]).astimezone(OSLO).strftime("%H:%M"), "ok": True, "says": "Speed and density for the night. The timing is uncertain."})
    except Exception as e:
        print("Enlil failed", repr(e), file=sys.stderr); en = None
        checks.append({"source": "Solar wind forecast, NOAA WSA-Enlil", "time": stamp(), "ok": False, "says": "Could not be reached."})

    ms = [moon(t, 69.4, 19.5) for t in hours]
    lit = ms[24 - BASE][1]
    out_spots = []
    for s in spots:
        src = {n: s[n] for n in ("met", "ECMWF", "ICON") if n in s}
        if not src: continue
        main_ = src.get("met") or next(iter(src.values()))
        def clear(m, i):
            v = [m[k][i] for k in ("low", "mid", "high")]
            if None in v: return None
            hi = 0.5 if lit > .5 and ms[i][0] > 0 else 0.25
            return (1 - v[0]/100) * (1 - v[1]/100) * (1 - hi*v[2]/100)
        per = {n: [clear(m, i) for i in range(len(hours))] for n, m in src.items()}
        if E: per["ensemble"] = [None if x != x else 1 - float(x) for x in E[s["id"]].mean(axis=1)]
        # The local 2.5 km forecasts (MET and its ensemble) count double.
        chance = []
        for i in range(len(hours)):
            v = [(per[n][i], 2 if n in ("met", "ensemble") else 1) for n in per if per[n][i] is not None]
            chance.append(round(100*sum(a*w for a, w in v)/sum(w for _, w in v)) if v else None)
        d = s["drive"]/60
        first = math.ceil(START + d)
        best = None
        for a in range(first, LAST):
            for n in (2, 3):
                b = a + n
                if b + d > LAST: continue
                c = [chance[h - BASE] for h in range(a, b + 1)]
                if None in c: continue
                sc = 0.6*sum(c)/len(c) + 0.4*min(c) - 4*max(0, b + d - NORMAL_END) - 2*(a - first) - 2*d + (2 if n == 3 else 0)
                w = [x for x in (s.get("wind") or [])[a-BASE:b-BASE+1] if x is not None]
                if w: sc -= 2*max(0, max(w) - 8)
                if best is None or sc > best["score"]:
                    each = {k: round(100*sum(v[h-BASE] for h in range(a, b+1))/(n+1)) for k, v in per.items() if None not in v[a-BASE:b-BASE+1]}
                    best = {"score": round(sc), "from": a, "to": b, "clear": round(sum(c)/len(c)), "worst": min(c), "models": each}
        # Chance of at least one hour with a real gap, between arrival and the latest time to turn back.
        s["best"] = best; a, b = max(math.ceil(START + d), math.ceil(now.hour + (24 if now.hour < 6 else 0) + now.minute/60)) - BASE, math.floor(LAST - d) - BASE
        gap = gaps.chance(E[s["id"]], a, b) if E and b > a else None
        road = roads.judge(s, {p["id"]: p for p in points}, fin)
        out_spots.append({k: s[k] for k in ("id", "name", "area", "dir", "extra", "drive", "lat", "lon") if k in s} | {"cloud": main_, "chance": chance,
            "wind": s.get("wind"), "gust": s.get("gust"), "temp": s.get("temp"), "rain": s.get("rain"), "best": best, "gap": gap, "road": road, "via": s["via"], "models": {k: [None if x is None else round(100*x) for x in v] for k, v in per.items()},
            "gaps": [[gaps.chance(E[s["id"]], i, j) for j in range(i + 1, len(hours))] for i in range(len(hours) - 1)] if E else None,
            "cams": [[c["doc"], c["id"]] for c in cams_for(s, cams)]})
    out_spots.sort(key=lambda s: -(s["best"]["score"] if s["best"] else -999))
    doc = {"date": str(day), "updatedAt": datetime.now(UTC).isoformat(timespec="seconds"), "weatherAt": datetime.now(UTC).isoformat(timespec="seconds") if sum("met" in s for s in spots) >= .8*len(spots) else None,
           "hours": [h % 24 for h in range(BASE, END+1)], "h0": BASE,
           "spots": out_spots, "mins": {p["id"]: p["drive"] for p in points}, "tt": tt, "pos": {p["id"]: [p["lat"], p["lon"]] for p in points}, "names": {p["id"]: p["name"] for p in points}, "kp": kp, "enlil": en, "space": sw, "moon": {"lit": round(100*lit), "alt": [round(m[0], 1) for m in ms]}, "checks": checks, "t0": keys[0] + "Z", "cameras": camera_check(cams)}
    Path(out).write_text(json.dumps(doc, ensure_ascii=False))
    hh = lambda h: f"{int(h)%24:02d}:{round(h%1*60)%60:02d}"
    print("space", sw and {k: v for k, v in sw.items() if k != "series"}); print(day, "moon lit", doc["moon"]["lit"], "alt", doc["moon"]["alt"], "kp", kp)
    for s in out_spots:
        b = s["best"]
        print(f"{s['id']:14}", "gap", s["gap"], "road", s["road"], b and f"score {b['score']:4} clear {b['clear']:3}% worst {b['worst']:3}% {hh(b['from'])}-{hh(b['to'])} back {hh(b['to']+s['drive']/60)} {b['models']}", "chance", s["chance"], "wind", s["wind"])
    for c in checks: print(c)

if __name__ == "__main__":
    main(sys.argv[1])
