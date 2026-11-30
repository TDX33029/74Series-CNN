"""Export Protel2 netlists for the original 74CNN-BRD boards B01-B03, B11-B13.

Uses the official EasyEDA bridge on localhost:49620. The target project must be
active. Output: Simulation3/original_74CNN-BRD/<board>.net
"""
import json
import os
import re
import sys
import time
import urllib.request

BRIDGE = "http://localhost:49620"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "original_74CNN-BRD")
WANTED = [
    "B01_SUPERVISOR",
    "B02_TIMING",
    *[f"B03-{i}_MEMORY" for i in range(1, 9)],
    "B11-1_BUSFAB",
    "B11-2_BUSFAB",
    "B12-1_HOSTIO",
    "B12-2_HOSTIO",
    "B12-3_HOSTIO",
    "B13_LUT_REF",
]


def ex(code, timeout=300):
    req = urllib.request.Request(
        BRIDGE + "/execute",
        data=json.dumps({"code": code}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    return json.load(urllib.request.urlopen(req, timeout=timeout)).get("result")


def main():
    os.makedirs(OUT, exist_ok=True)
    boards = ex("return await eda.dmt_Board.getAllBoardsInfo();")
    pages = ex("return await eda.dmt_Schematic.getAllSchematicPagesInfo();")
    by_sch = {}
    for p in pages:
        by_sch.setdefault(p.get("parentSchematicUuid"), []).append(p)

    by_name = {}
    for b in boards:
        by_name.setdefault(b.get("name"), b)

    results = []
    for name in WANTED:
        b = by_name.get(name)
        if not b:
            print(f"!! {name}: board not found")
            results.append((name, "NO_BOARD"))
            continue
        sch = b.get("schematic") or {}
        sch_uuid = sch.get("uuid")
        plist = by_sch.get(sch_uuid, [])
        if not plist:
            print(f"!! {name}: no pages for schematic {sch_uuid}")
            results.append((name, "NO_PAGES"))
            continue
        page = sorted(plist, key=lambda p: (p.get("name") or "", p.get("uuid") or ""))[0]
        page_uuid = page["uuid"]
        r = ex(f"""
const tabId = await eda.dmt_EditorControl.openDocument("{page_uuid}");
await new Promise(r => setTimeout(r, 1200));
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.documentType !== 1) {{
  return {{err: "not schematic page after open: " + (doc && doc.documentType)}};
}}
let file = null, err = null;
try {{ file = await eda.sch_ManufactureData.getNetlistFile("nl", "Protel2"); }}
catch (e) {{ err = String(e); }}
if (!file) return {{err: err || "netlist file undefined"}};
const text = await file.text();
try {{ await eda.dmt_EditorControl.closeDocument(tabId); }} catch (e) {{}}
return {{text: text}};
""")
        if not isinstance(r, dict) or "text" not in r:
            print(f"!! {name}: export failed: {str(r)[:300]}")
            results.append((name, "FAIL"))
            continue
        text = r["text"]
        fn = re.sub(r"[^A-Za-z0-9_.-]", "_", name) + ".net"
        path = os.path.join(OUT, fn)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        ncomp = text.count("\n[")
        nnet = text.count("\n(")
        print(f"ok {name:18} comps~{ncomp:4} nets~{nnet:4} bytes={len(text):8d} -> {fn}")
        results.append((name, "OK"))
    print("\n=== summary ===")
    ok = sum(1 for _, s in results if s == "OK")
    print(f"{ok}/{len(results)} boards exported")
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
