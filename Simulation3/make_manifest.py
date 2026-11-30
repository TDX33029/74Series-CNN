# -*- coding: utf-8 -*-
"""Build MANIFEST.csv + SHA256SUMS.txt for the Simulation3 deliverables."""
import csv
import hashlib
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
rows = list(csv.DictReader(open(os.path.join(HERE, "connectivity", "BOARDS.csv"), encoding="utf-8-sig")))
manifest = {}
for b in json.load(open(os.path.join(HERE, "MANIFEST.json"), encoding="utf-8"))["boards"]:
    manifest[b["board"]] = b

out = []
for r in rows:
    board = r["board"]
    if board == "B05A-4_POOL1":
        path = "B05/B05A-4_POOL1.PATCHED.net"
        role = "simulation-ready patch (raw kept as .raw.net)"
    else:
        path = r["module"] + "/" + board + ".net"
        role = "strict EDA export"
    p = os.path.join(HERE, path.replace("/", os.sep))
    h = hashlib.sha256(open(p, "rb").read()).hexdigest()
    out.append({"module": r["module"], "group": r["group"], "board": board,
                "file": path, "parts": r["parts"], "role": role, "sha256": h})
with open(os.path.join(HERE, "MANIFEST.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
    w.writeheader()
    w.writerows(out)

sums = []
for root, dirs, files in os.walk(HERE):
    dirs[:] = [d for d in dirs if d not in ("__pycache__",)]
    for fn in files:
        if fn.endswith((".net", ".json", ".csv", ".md", ".py", ".txt")) and fn != "SHA256SUMS.txt":
            p = os.path.join(root, fn)
            rel = os.path.relpath(p, HERE).replace("\\", "/")
            sums.append((hashlib.sha256(open(p, "rb").read()).hexdigest(), rel))
with open(os.path.join(HERE, "SHA256SUMS.txt"), "w", encoding="utf-8", newline="\n") as f:
    for h, rel in sorted(sums, key=lambda x: x[1]):
        f.write("%s  %s\n" % (h, rel))
print("manifest", len(out), "sha entries", len(sums))
