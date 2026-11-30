# -*- coding: utf-8 -*-
"""Strictly export the current EDA schematic netlists (Protel2) of B04R + B05..B10.

Source of truth: live EasyEDA project, official bridge localhost:49620.
Board/page UUIDs come from tools/split_rebuild_20261126/.work/auth/split_projects.json.
"""
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
SPLIT = os.path.join(os.path.dirname(ROOT), "tools", "split_rebuild_20261126")
PROJECTS = os.path.join(SPLIT, ".work", "auth", "split_projects.json")
BRIDGE = "http://localhost:49620"
WINDOW = "35cac0c1-9d15-43d1-bd88-4a82f0560a9a"  # automation window, NOT BM1746N1

GROUPS = [
    ("B04R_CONV1", "B04", 11),
    ("B05A_POOL1", "B05", 4),
    ("B06A_CONV2", "B06", 10),
    ("B07A_POOL2", "B07", 4),
    ("B08A_FC1", "B08", 12),
    ("B09A_FC2", "B09", 12),
    ("B10A_ARGMAX", "B10", 4),
]


def bridge(code, timeout=240):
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
    p = subprocess.run(["easyeda"] + args, capture_output=True, text=True, encoding="utf-8", timeout=timeout)
    if p.returncode != 0:
        raise RuntimeError("CLI failed: %s\n%s\n%s" % (" ".join(args), p.stdout[-2000:], p.stderr[-2000:]))
    return p.stdout


def open_project(project_uuid):
    out = cli([
        "project", "open", "--project-uuid", project_uuid,
        "--allow-discard-unsaved", "--skip-version-check", "--window", WINDOW,
    ])
    time.sleep(1.0)
    info = bridge("return await eda.dmt_Project.getCurrentProjectInfo();")
    if info.get("uuid") != project_uuid:
        raise RuntimeError("project focus mismatch: wanted %s got %s" % (project_uuid, info.get("uuid")))
    return info


def export_page(page_uuid):
    code = f"""
const tabId = await eda.dmt_EditorControl.openDocument("{page_uuid}");
await new Promise(r => setTimeout(r, 1500));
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
        raise RuntimeError("export failed: %s" % str(r)[:300])
    text = r["text"].replace("\r\n", "\n")
    if "PROTEL NETLIST" not in text[:200]:
        raise RuntimeError("unexpected netlist header: %s" % text[:80])
    return text


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else None
    meta = json.load(open(PROJECTS, encoding="utf-8"))
    rows = []
    for group, folder, expected_n in GROUPS:
        if only and only != folder:
            continue
        g = meta[group]
        boards = g["boards"]
        if len(boards) != expected_n:
            raise RuntimeError("%s expected %d boards, json has %d" % (group, expected_n, len(boards)))
        print("\n== %s (%d boards) ==" % (group, len(boards)), flush=True)
        open_project(g["uuid"])
        outdir = os.path.join(ROOT, folder)
        os.makedirs(outdir, exist_ok=True)
        for i, (bname, b) in enumerate(boards.items(), 1):
            text = export_page(b["pg"])
            fn = bname + ".net"
            path = os.path.join(outdir, fn)
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
            sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
            ncomp = text.count("\n[")
            nnet = text.count("\n(")
            rows.append({
                "group": group, "module": folder, "board": bname,
                "schematic_page": b["pg"], "pcb": b["p"],
                "file": folder + "/" + fn, "bytes": len(text.encode("utf-8")),
                "components_marker": ncomp, "nets_marker": nnet, "sha256": sha,
            })
            print("  %2d/%d %-22s comps~%-4d nets~%-4d %s" % (i, len(boards), bname, ncomp, nnet, fn), flush=True)
    if not only:
        with open(os.path.join(ROOT, "MANIFEST.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump({"generated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "bridge": BRIDGE,
                       "window": WINDOW, "boards": rows}, f, ensure_ascii=False, indent=2)
        print("\nMANIFEST.json: %d boards" % len(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
