import json, os, subprocess, sys, glob, shutil, time

ROOT   = r"D:\Document\tempPrj\74Series-CNN"
WORK   = os.path.join(ROOT, "tools", "B04_batch", "_work")
DATA   = os.path.join(ROOT, "tools", "B04_batch", "data")
NETSRC = os.path.join(ROOT, "netlist_compare_v2", "jlc_netlists")
BRIDGE = os.path.join(ROOT, "tools", "bridge_run.py")
EXPORT = os.path.join(ROOT, "tools", "layout_tools", "export_board.py")
PROJ   = "86c1d8c59be2462ebb49fab075a5c297"

BOARDS = [
    ("B04-1_CONV1", "57b3a17d097a9dc8"),
    ("B04-2_CONV1", "1595c28f09776867"),
    ("B04-3_CONV1", "63e51bbf27830514"),
    ("B04-4_CONV1", "927fcbdb96452313"),
    ("B04-5_CONV1", "4f27caeb9456f979"),
    ("B04-6_CONV1", "8895b32d49c2124b"),
]

def call_bridge(code, tag):
    jsf = os.path.join(WORK, tag + ".js")
    outf = os.path.join(WORK, tag + ".json")
    with open(jsf, "w", encoding="utf-8") as f:
        f.write(code)
    p = subprocess.run([sys.executable, "-I", BRIDGE, jsf, outf],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        return None, f"rc={p.returncode} stdout={p.stdout[-300:]} stderr={p.stderr[-300:]}"
    try:
        with open(outf, encoding="utf-8") as f:
            return json.load(f), None
    except Exception as e:
        return None, f"bad result file: {e}"

def health():
    code = ("let info=null,err=null;"
            "try{info=await eda.dmt_SelectControl.getCurrentDocumentInfo();}catch(e){err=String(e);}"
            "return JSON.stringify({edaConnected:(err===null&&!!info),"
            "info:info?{uuid:info.uuid,documentType:info.documentType}:null,error:err});")
    return call_bridge(code, "health")

def open_verify(uuid):
    code = ("const PROJ='%s';const TARGET='%s';" % (PROJ, uuid) +
            "let err=null,doc=null;"
            "try{await eda.dmt_Project.openProject(PROJ);}catch(e){err='openProject:'+String(e);}"
            "try{await eda.dmt_EditorControl.openDocument(TARGET);}catch(e){err=(err||'')+' openDocument:'+String(e);}"
            "try{doc=await eda.dmt_SelectControl.getCurrentDocumentInfo();}catch(e){err=(err||'')+' docinfo:'+String(e);}"
            "return JSON.stringify({expect:TARGET,current:(doc&&doc.uuid)||null,"
            "uuidMatch:!!(doc&&doc.uuid===TARGET),error:err});")
    return call_bridge(code, "open_" + uuid)

def export_board(uuid, outpath):
    p = subprocess.run([sys.executable, "-I", EXPORT, uuid, outpath],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, p.stdout[-600:], p.stderr[-400:]

def main():
    summary = []
    for h_try in range(3):
        h, e = health()
        print("HEALTH", h, e, flush=True)
        if h and h.get("edaConnected"):
            break
        time.sleep(30)
    else:
        print("FATAL: EDA health failed 3x - manual restart required", flush=True)
        sys.exit(9)

    for board, uuid in BOARDS:
        rec = {"board": board, "uuid": uuid}
        ok = False
        for attempt in range(3):
            ov, err = open_verify(uuid)
            if err is None and ov and ov.get("uuidMatch"):
                ok = True
                rec["open_verify"] = ov
                break
            print("  open attempt %d fail: %s %s" % (attempt+1, ov, err), flush=True)
            time.sleep(5)
        if not ok:
            rec["status"] = "OPEN_FAIL"
            summary.append(rec)
            print("BOARD FAIL", board, rec, flush=True)
            continue
        outpath = os.path.join(DATA, board + "_board.json")
        rc, so, se = export_board(uuid, outpath)
        if rc != 0 or not os.path.exists(outpath):
            rec["status"] = "EXPORT_FAIL"; rec["rc"] = rc; rec["so"] = so; rec["se"] = se
            summary.append(rec)
            print("BOARD FAIL", board, rec, flush=True)
            continue
        nets = sorted(glob.glob(os.path.join(NETSRC, board + "__*.net")))
        netdir = os.path.join(DATA, board + "_netlist")
        os.makedirs(netdir, exist_ok=True)
        for n in nets:
            shutil.copy2(n, os.path.join(netdir, os.path.basename(n)))
        rec["status"] = "OK"; rec["board_json"] = outpath; rec["n_nets"] = len(nets)
        rec["export_stdout"] = so.strip()
        summary.append(rec)
        print("BOARD OK", board, "nets=", len(nets), so.strip(), flush=True)

    with open(os.path.join(WORK, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print("DONE", flush=True)

if __name__ == "__main__":
    main()
