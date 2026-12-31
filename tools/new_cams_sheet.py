"""Contact sheet of the website's cameras that the Claude app does not have. Usage: python3 new_cams_sheet.py out.jpg"""
import io, json, sys, urllib.request
from pathlib import Path
from PIL import Image, ImageDraw
C = json.loads((Path(__file__).parent/"../pipeline/cams.json").read_text()); C = [c for c in C if c["id"] in "hatteng rasteby berghei1 berghei2 reinoya sorkjosen2 sorkjosen3 skjervoy1 reisa2 tromsdalen finnsaeter stongland".split() and "url" in c]
W = Image.new("RGB", (1500, 200*((len(C)+4)//5))); d = ImageDraw.Draw(W)
for k, c in enumerate(C):
    x, y = k%5*300, k//5*200
    try:
        with urllib.request.urlopen(urllib.request.Request(c["url"], headers={"User-Agent": "aurora-spot-planner/1.0"}), timeout=20) as r: t = (r.headers["Last-Modified"] or "")[5:22]; i = Image.open(io.BytesIO(r.read())).convert("RGB")
        i.thumbnail((290, 180)); W.paste(i, (x, y+15)); d.text((x, y), c["id"]+" "+t+" UTC", fill="white")
    except Exception as e: d.text((x, y), c["id"]+" failed "+repr(e)[:30], fill="red")
W.save(sys.argv[1])
