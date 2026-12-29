"""Road risk on the way to each spot. Norway: judged from MET weather along the route, NOT an official road report.
Finland (E8 from Kilpisjärvi): official Fintraffic road forecast."""
import json, urllib.request
from datetime import datetime, timedelta, timezone
UA = {"User-Agent": "aurora-spot-planner/1.0"}

def finland():
    """Worst official condition for Karesuvanto to Kilpisjärvi over the coming night, as (text, time) or None."""
    u = "https://tie.digitraffic.fi/api/weather/v1/forecast-sections-simple/forecasts"
    import gzip
    r = urllib.request.urlopen(urllib.request.Request(u, headers=UA | {"Accept-Encoding": "gzip"}), timeout=30)
    b = r.read(); d = json.loads(gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b)
    now = datetime.now(timezone.utc)
    f = [x for s in d["forecastSections"] if s["id"] == "00021_216_000_0" for x in s["forecasts"]
         if now - timedelta(hours=2) < datetime.fromisoformat(x["time"].replace("Z", "+00:00")) < now + timedelta(hours=16)]
    rank = {"NORMAL_CONDITION": 0, "POOR_CONDITION": 1, "EXTREMELY_POOR_CONDITION": 2}
    if not any(x.get("overallRoadCondition") in rank for x in f): raise RuntimeError("no road condition in the answer")
    w = max((x for x in f if x.get("overallRoadCondition") in rank), key=lambda x: (rank[x["overallRoadCondition"]], bool(x.get("forecastConditionReason"))))
    why = w.get("forecastConditionReason") or {}
    bits = [str(why["roadCondition"]).replace("_", " ").lower()] if why.get("roadCondition") else []
    if any((x.get("forecastConditionReason") or {}).get("freezingRainCondition") for x in f): bits.append("freezing rain")
    lvl = rank[w["overallRoadCondition"]]
    return lvl, ["normal", "poor", "very poor"][lvl] + (": " + ", ".join(bits) if bits else "")

def judge(spot, points, fin):
    """points: {id: {name, temp, rain, gust, fog}} hourly from 16:00."""
    way = ["tromso", *spot["via"], spot["id"]]; level, notes, known = 0, {}, 0
    end = (spot.get("best") or {}).get("to") or min(24, 28 - spot["drive"]/60)
    for p in way:
        w = points.get(p)
        if not w or w.get("temp") is None: continue
        frac = min(1, w["drive"]/spot["drive"])
        for t in (19 + frac*spot["drive"]/60, end + (1 - frac)*spot["drive"]/60):
            h = min(14, max(0, round(t) - 16)); T, R, G, F = (w[k][h] for k in ("temp", "rain", "gust", "fog"))
            if T is None or R is None: continue
            known += 1; at = w["name"]
            def hit(l, k):
                nonlocal level; level = max(level, l); notes.setdefault(k, []).append((l, at))
            if R >= 0.1 and 0 < T <= 4: hit(2 if R >= 0.5 and T <= 2 else 1, "Rain or sleet near 0 °C, ice possible")
            if R >= 0.1 and T <= 0: hit(2 if R >= 1.5 else 1, "Heavy snowfall" if R >= 1.5 else "Fresh snow")
            if R < 0.1 and -2 <= T <= 2: hit(1, "Near 0 °C, wet patches can freeze")
            if G is not None and G >= 15: hit(2 if G >= 20 else 1, "Strong gusts, drifting snow possible")
            if F is not None and F >= 50: hit(1, "Fog")
    text = []
    for k, v in sorted(notes.items(), key=lambda kv: -max(x[0] for x in kv[1])):
        at = list(dict.fromkeys(a for _, a in v)); text.append(k + ": " + ", ".join(at) + ".")
    if "kilpisjarvi" in way[:-1]:
        if fin: level = max(level, fin[0]); text.append(f"Fintraffic road forecast, Kilpisjärvi to Karesuvanto: {fin[1]}.")
        else: text.append("The Finnish road forecast could not be loaded.")
    if not known: return {"level": None, "text": ["No weather data for this route."]}
    return {"level": level, "text": text or ["No ice, snow, wind or fog signal in the forecast along the way."]}
