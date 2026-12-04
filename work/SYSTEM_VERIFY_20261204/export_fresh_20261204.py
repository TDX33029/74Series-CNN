# -*- coding: utf-8 -*-
"""Fresh export of the live EasyEDA system.

Phase 1: original 74CNN-BRD project -> B01,B02,B03-1..8 and old B11-1..B13.
Phase 2: rebuilt projects -> B04R..B10A and B11A/B12A/B13A.
Phase 3: connector-pad truth for every B04..B10 board (60-pin / 64-pin headers).

All data comes from the live EDA via the official bridge (localhost:49620).
No historical netlist is used as a substitute.
"""
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
SPLIT = os.path.join(os.path.dirname(os.path.dirname(ROOT)), "tools", "split_rebuild_20261126")
PROJECTS = os.path.join(SPLIT, ".work", "auth", "split_projects.json")
BRIDGE = "http://127.0.0.1:49620"
CLI = r"C:\Users\Lenovo\.local\bin\easyeda.exe"
ORIGINAL_UUID = "86c1d8c59be2462ebb49fab075a5c297"

ORIGINAL_PAGES = [
    ("B01", "B01_SUPERVISOR", "888fcfc01b919dd3"),
    ("B02", "B02_TIMING", "073c5b9a369532e2"),
    ("B03", "B03-1_MEMORY", "09a0b4a09b45eacb"),
    ("B03", "B03-2_MEMORY", "25db92838315de8c"),
    ("B03", "B03-3_MEMORY", "f3905698b1bec632"),
    ("B03", "B03-4_MEMORY", "489ac956ed7057d6"),
    ("B03", "B03-5_MEMORY", "ea6a01498e018e51"),
    ("B03", "B03-6_MEMORY", "caa397401d1e3e72"),
    ("B03", "B03-7_MEMORY", "356aa60483f542ea"),
    ("B03", "B03-8_MEMORY", "df0000dbd160c54c"),
    ("B11_OLD", "B11-1_BUSFAB", "fc043957ef9ae6cf"),
    ("B11_OLD", "B11-2_BUSFAB", "1694ae4761c7ccde"),
    ("B12_OLD", "B12-1_HOSTIO", "04ae50cbc5485b71"),
    ("B12_OLD", "B12-2_HOSTIO", "cff1e61f3038c846"),
    ("B12_OLD", "B12-3_HOSTIO", "fbbd4ac1252d9d62"),
    ("B13_OLD", "B13_LUT_REF", "6374f5fd06e29d61"),
]

GROUPS = [
    ("B04R_CONV1", "B04R", 11),
    ("B05A_POOL1", "B05", 4),
    ("B06A_CONV2", "B06", 10),
    ("B07A_POOL2", "B07", 4),
    ("B08A_FC1", "B08", 12),
    ("B09A_FC2", "B09", 12),
    ("B10A_ARGMAX", "B10", 4),
    ("B11A_BUSFAB", "B11A", 2),
    ("B12A_HOSTIO", "B12A", 3),
    ("B13A_LUT", "B13A", 1),
]


def bridge(code, timeout=300):
    req = urllib.request.Request(
        BRIDGE + "/execute",
        data=json.dumps({"code": code}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    payload = json.load(urllib.request.urlopen(req, timeout=timeout))
    if payload.get("error"):
        raise RuntimeError(payload["error"])
    return payload.get("result")


def cli(args, timeout=180):
    env = dict(os.environ, MSYS_NO_PATHCONV="1")
    p = subprocess.run([CLI] + args, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout, env=env)
    if p.returncode != 0:
        raise RuntimeError("CLI failed: %s\n%s\n%s" % (" ".join(args), p.stdout[-1500:], p.stderr[-1500:]))
    return p.stdout


def current_window():
    raw = cli(["health"])
    start = raw.find('{\n  "status"')
    if start < 0:
        start = raw.find('{\n')
    payload = json.loads(raw[start:]) if start >= 0 else json.loads(raw)
    wins = payload["found"]["raw"]["windows"]
    if not wins:
        raise RuntimeError("no connected EDA window")
    return wins[0]["windowId"]


def current_project_uuid():
    info = bridge("return await eda.dmt_Project.getCurrentProjectInfo();")
    return (info or {}).get("uuid"), info


def open_project(target_uuid, win):
    cur, _ = current_project_uuid()
    if cur == target_uuid:
        return
    # official API first
    ok = None
    try:
        ok = bridge(f"return await eda.dmt_Project.openProject(\"{target_uuid}\");", timeout=300)
    except Exception as e:
        print("  bridge openProject error:", str(e)[:200], flush=True)
    time.sleep(3)
    cur, info = current_project_uuid()
    if cur == target_uuid:
        return
    # CLI fallback
    try:
        cli(["project", "open", "--project-uuid", target_uuid,
             "--allow-discard-unsaved", "--skip-version-check", "--window", win], timeout=300)
    except Exception as e:
        print("  CLI project open error:", str(e)[:300], flush=True)
    for _ in range(20):
        time.sleep(2)
        cur, info = current_project_uuid()
        if cur == target_uuid:
            return
    raise RuntimeError("project focus mismatch: wanted %s got %s (api=%r)" % (target_uuid, cur, ok))


def export_page(page_uuid):
    code = f"""
const tabId = await eda.dmt_EditorControl.openDocument("{page_uuid}");
await new Promise(r => setTimeout(r, 1600));
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.documentType !== 1 || doc.uuid !== "{page_uuid}") {{
  return {{err: "not the requested schematic page", doc: doc}};
}}
let f = null, err = null;
try {{ f = await eda.sch_ManufactureData.getNetlistFile("nl", "Protel2"); }}
catch (e) {{ err = String(e); }}
if (!f) return {{err: err || "getNetlistFile returned null"}};
const text = await f.text();
try {{ await eda.dmt_EditorControl.closeDocument(tabId); }} catch (e) {{}}
return {{text: text}};
"""
    r = bridge(code)
    if not isinstance(r, dict) or "text" not in r:
        raise RuntimeError("export failed: %s" % str(r)[:400])
    text = r["text"].replace("\r\n", "\n")
    if "PROTEL NETLIST" not in text[:300]:
        raise RuntimeError("unexpected netlist header: %s" % text[:120])
    return text


def save_net(outdir, module, board, page_uuid, text, rows):
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, board + ".net")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
    rows.append({
        "module": module, "board": board, "page": page_uuid,
        "file": os.path.relpath(path, ROOT).replace("\\", "/"),
        "bytes": len(text.encode("utf-8")),
        "components_marker": text.count("\n["),
        "nets_marker": text.count("\n("),
        "sha256": sha,
    })
    print("    %-22s %8d bytes comps~%-4d nets~%-4d %s" %
          (board, len(text.encode("utf-8")), text.count("\n["), text.count("\n("), sha[:12]), flush=True)


def export_original(rows):
    cur, _ = current_project_uuid()
    if cur != ORIGINAL_UUID:
        raise RuntimeError("original project not current: %s" % cur)
    print("== original project ==", flush=True)
    out = os.path.join(ROOT, "nets", "original")
    for i, (module, board, page) in enumerate(ORIGINAL_PAGES, 1):
        print("  %2d/%d %s" % (i, len(ORIGINAL_PAGES), board), flush=True)
        text = export_page(page)
        save_net(out, module, board, page, text, rows)


def export_groups(rows):
    meta = json.load(open(PROJECTS, encoding="utf-8"))
    win = current_window()
    for group, module, expected_n in GROUPS:
        g = meta[group]
        boards = g["boards"]
        if len(boards) != expected_n:
            raise RuntimeError("%s expected %d boards, json has %d" % (group, expected_n, len(boards)))
        print("\n== %s (%d boards) ==" % (group, len(boards)), flush=True)
        open_project(g["uuid"], win)
        out = os.path.join(ROOT, "nets", module)
        for i, (bname, b) in enumerate(boards.items(), 1):
            print("  %2d/%d %s" % (i, len(boards), bname), flush=True)
            text = export_page(b["pg"])
            save_net(out, module, bname, b["pg"], text, rows)
    return meta


def read_connector_pads(meta, outpath):
    """Read every J* component with >=30 pads from live PCB, preserving pad net names."""
    win = current_window()
    all_rows = []
    for group, module, expected_n in GROUPS[:7]:
        g = meta[group]
        print("\n== PCB connector pads %s ==" % group, flush=True)
        open_project(g["uuid"], win)
        for i, (bname, b) in enumerate(g["boards"].items(), 1):
            pcb_uuid = b["p"]
            code = f"""
const tabId = await eda.dmt_EditorControl.openDocument("{pcb_uuid}");
await new Promise(r => setTimeout(r, 1600));
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.documentType !== 3 || doc.uuid !== "{pcb_uuid}") {{
  return {{err: "not the requested PCB", doc: doc}};
}}
const comps = await eda.pcb_PrimitiveComponent.getAll();
const out = [];
for (const c of comps) {{
  const des = c.getState_Designator() || "";
  if (!des.startsWith("J")) continue;
  const pins = await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId());
  if (!pins || pins.length < 30) continue;
  out.push({{
    designator: des,
    footprint: c.getState_Footprint(),
    layer: c.getState_Layer(),
    x: c.getState_X(), y: c.getState_Y(),
    pads: pins.map(p => ({{
      n: p.getState_PadNumber(), net: p.getState_Net() || "",
      x: p.getState_X(), y: p.getState_Y(), layer: p.getState_Layer()
    }}))
  }});
}}
try {{ await eda.dmt_EditorControl.closeDocument(tabId); }} catch (e) {{}}
return {{comps: out, totalComponents: comps.length}};
"""
            r = bridge(code)
            if not isinstance(r, dict) or "comps" not in r:
                raise RuntimeError("PCB connector read failed %s: %s" % (bname, str(r)[:300]))
            all_rows.append({
                "group": group, "module": module, "board": bname,
                "pcb": pcb_uuid,
                "totalComponents": r["totalComponents"],
                "connectors": r["comps"],
            })
            names = ", ".join("%s(%d,%s)" % (c["designator"], len(c["pads"]), c["footprint"]) for c in r["comps"])
            print("  %2d/%d %-22s comps=%-4d %s" % (i, len(g["boards"]), bname, r["totalComponents"], names), flush=True)
    with open(outpath, "w", encoding="utf-8", newline="\n") as f:
        json.dump(all_rows, f, ensure_ascii=False, indent=1)
    print("wrote", outpath, len(all_rows), "boards", flush=True)


def main():
    phase = sys.argv[1] if len(sys.argv) > 1 else "all"
    rows = []
    rows_path = os.path.join(ROOT, "manifest_fresh.json")
    if phase in ("all", "original"):
        export_original(rows)
    if phase in ("all", "groups"):
        meta = export_groups(rows)
    if phase in ("all", "groups"):
        with open(rows_path, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                       "bridge": BRIDGE, "boards": rows}, f, ensure_ascii=False, indent=2)
    if phase == "pads":
        meta = json.load(open(PROJECTS, encoding="utf-8"))
        read_connector_pads(meta, os.path.join(ROOT, "connector_pads_fresh.json"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
