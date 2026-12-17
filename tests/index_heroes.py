"""Build optional, deterministic composition hints. Edge energy is not a face detector."""
import json
from pathlib import Path
import sys
from PIL import Image, ImageFilter, ImageStat

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
from canvas_facts import ASPECT_PRESETS


def analyze(path):
    with Image.open(path) as source:
        w,h = source.size
        gray = source.convert("L").resize((96,96))
    edges = gray.filter(ImageFilter.FIND_EDGES)
    areas = {"left":(1,1,39,95),"right":(57,1,95,95),"top":(1,1,95,39),"bottom":(1,57,95,95)}
    zones = {}
    for name,rect in areas.items():
        stats = ImageStat.Stat(gray.crop(rect))
        energy = ImageStat.Stat(edges.crop(rect)).mean[0]
        zones[name] = [round(x,2) for x in (stats.mean[0],stats.stddev[0],energy)]
    ranked = sorted(zones,key=lambda z:zones[z][1]+zones[z][2]*2)
    cells = [(ImageStat.Stat(edges.crop((x,y,x+40,y+40))).mean[0],x,y)
             for x in range(1,56,6) for y in range(1,56,6)]
    peak,x,y = max(cells)
    focus = [round(v/96,3) for v in (x,y,x+40,y+40)]
    crops = {}
    for aspect,(a,b) in ASPECT_PRESETS.items():
        ratio = a*h/(w*b)
        dw,dh = min(1,ratio),min(1,1/ratio)
        def axis(lo,hi,span):
            start = min(1-span,max(0,(lo+hi-span)/2))
            return (start/(1-span) if span<1 else .5, min(1,span/(hi-lo)))
        px,fx = axis(focus[0],focus[2],dw)
        py,fy = axis(focus[1],focus[3],dh)
        crops[aspect] = [round(px,3),round(py,3),round(1-fx*fy,3)]
    return dict(source=[w,h], zones=zones, safe=ranked[0], focus=focus, crops=crops,
                confidence="low" if peak < 1.35*sum(c[0] for c in cells)/len(cells)+1 else "medium",
                reviewed=False)


if __name__ == "__main__":
    folder = ROOT/"assets/curated_heroes"
    file = folder/"manifest.json"
    data = json.loads(file.read_text(encoding="utf-8"))
    for row in data["heroes"]:
        if not row.get("composition",{}).get("reviewed"):
            row["composition"] = analyze(folder/row["file"])
    data["composition_schema"] = dict(zones=["luma","stddev","edge"],focus="normalized xyxy",
                                     crops=["object_position_x","object_position_y","focus_loss"])
    file.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
