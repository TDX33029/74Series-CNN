#!/usr/bin/env python3
"""Map DRC Clearance violations to the visible (deletable) new copper object.

Usage: python -I analyze_clearance.py <drc_file> <track_file> <via_file> <out_file>
"""
import json
import sys

drc_file, track_file, via_file, out_file = sys.argv[1:5]


def load_first_json(path):
    s = open(path, encoding="utf-8").read().lstrip()
    return json.JSONDecoder().raw_decode(s)[0]


drc = load_first_json(drc_file)
trk = load_first_json(track_file)
via = load_first_json(via_file)
lines = {l["primitiveId"]: l for l in trk["result"]["lines"]}
vias = {v["primitiveId"]: v for v in via["result"]["vias"]}
cl = [v for v in drc["violations"] if v["rule"] == "Clearance Error"]
tracks_to_delete = []
vias_to_delete = []
details = []
for v in cl:
    ids = v.get("objs", [])
    visible = []
    for i in ids:
        if i in lines:
            l = lines[i]
            visible.append({"id": i, "kind": "track", "net": l["net"], "layer": l["layer"],
                            "width": l["lineWidth"],
                            "from": [l["startX"], l["startY"]], "to": [l["endX"], l["endY"]]})
            if i not in tracks_to_delete:
                tracks_to_delete.append(i)
        elif i in vias:
            z = vias[i]
            visible.append({"id": i, "kind": "via", "net": z.get("net")})
            if i not in vias_to_delete:
                vias_to_delete.append(i)
    details.append({"objType": v["objType"], "drcNet": v["net"], "layer": v["layer"],
                    "x": v["x"], "y": v["y"], "message": v["message"],
                    "objs": ids, "visible": visible})
out = {"clearanceCount": len(cl), "tracksToDelete": tracks_to_delete,
       "viasToDelete": vias_to_delete, "details": details}
json.dump(out, open(out_file, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("Clearance:", len(cl), "unique deletable tracks:", len(tracks_to_delete),
      "vias:", len(vias_to_delete),
      "unmatched:", sum(1 for d in details if not d["visible"]))
for d in details:
    print(" ", d["objType"], "drcNet=", d["drcNet"], "->",
          [(v["kind"], v["net"]) for v in d["visible"]] or "NO VISIBLE OBJ")
