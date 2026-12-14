import subprocess, os, json, time, sys
WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
PROJ = "5218875c427a46369f7d4bcb0aa34f82"
SCHEMATIC = "34935b5642fc0c34"
LIB = "0819f05c4eef4c71ace90d822a990e87"
DEVICES = {
    "2x8": ("bbb7102c122e43ac96d56d25af3abd64", "HDR-TH_16P-P2.54-V-M-R2-C8-S2.54"),
    "1x8": ("bb3fd46657bf4a9681e23a6dd985a212", "HDR-TH_8P-P2.54-V-M"),
    "1x4": ("9b540f58c6ad4e26b03d1a299cfb1108", "HDR-TH_4P-P2.54-V-M"),
}
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "place_io_groups.log"), "a", encoding="utf-8")
def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True); logf.write(s + "\n"); logf.flush()
def run(args, timeout=600, tag=""):
    t0 = time.time()
    try:
        p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, env=env)
        rc, out, err = p.returncode, p.stdout or "", p.stderr or ""
    except subprocess.TimeoutExpired:
        rc, out, err = -99, "", "TIMEOUT"
    log(tag, "rc", rc, f"t={time.time()-t0:.0f}s")
    if rc != 0: log(" OUTtail:", (out or "")[-600:].replace("\n", " "), (err or "")[-300:].replace("\n", " "))
    return rc, out, err
def parse(out):
    i = out.find('{')
    if i < 0: return None
    try:
        d, _ = json.JSONDecoder().raw_decode(out[i:]); return d
    except Exception: return None

def group_page_name(g):
    return "IO_" + g["letter"] + "_" + g["label"].split()[0].upper().replace("-", "_")

def group_designator(g):
    # short designator without underscores (sch connect DES:PIN parsing breaks on '_')
    return "IO" + g["letter"]

def do_group(g, page_uuid_existing=None, existing_des=None):
    letter = g["letter"]; spec = g["spec"]; nets = g["nets"]
    page_name = group_page_name(g)
    des = existing_des or group_designator(g)
    uid = "io-" + letter.lower() + "-" + g["label"].split()[0].lower().replace("-", "")
    dev_uuid, fp_name = DEVICES[spec]
    log(f"=== GROUP {letter} spec={spec} nets={len(nets)} page={page_name} des={des} uid={uid}")
    # 1) page
    if page_uuid_existing:
        page_uuid = page_uuid_existing
        log(" reuse page:", page_uuid)
    else:
        rc, out, err = run(["easyeda", "sch", "page-new", "--schematic", SCHEMATIC, "--window", WIN], timeout=300, tag=f"page-new-{letter}")
        d = parse(out)
        page_uuid = ((d or {}).get("result") or {}).get("pageUuid")
        if not page_uuid:
            log(" FAIL page-new", out[-800:]); return {"letter": letter, "ok": False, "why": "page-new"}
        rc, out, err = run(["easyeda", "sch", "page-rename", "--page", page_uuid, "--name", page_name, "--window", WIN], timeout=300, tag=f"page-rename-{letter}")
        run(["easyeda", "doc", "switch", page_uuid, "--window", WIN], timeout=300, tag=f"switch-{letter}")
        # 2) place part at (200,300)
        rc, out, err = run(["easyeda", "sch", "place", "--lib", LIB, "--uuid", dev_uuid, "--x", "200", "--y", "300",
                           "--designator", des, "--unique-id", uid, "--doc", page_uuid, "--window", WIN], timeout=600, tag=f"place-{letter}")
        d = parse(out)
        if rc != 0 or not d or not d.get("ok"):
            log(" FAIL place", out[-800:]); return {"letter": letter, "ok": False, "why": "place", "page": page_uuid}
    # 3) connect pins 1..N
    conns = []
    for idx, net in enumerate(nets):
        pin = idx + 1
        rc, out, err = run(["easyeda", "sch", "connect", "--pin", f"{des}:{pin}", "--kind", "net_label", "--net", net,
                            "--doc", page_uuid, "--window", WIN], timeout=300, tag=f"conn-{letter}-{pin}")
        ok = (rc == 0 and '"ok": true' in out)
        conns.append({"pin": pin, "net": net, "ok": ok, "rc": rc})
        if not ok:
            log(" conn FAIL", pin, net, out[-500:])
    run(["easyeda", "sch", "save", "--doc", page_uuid, "--window", WIN], timeout=300, tag=f"sch-save-{letter}")
    # 4) verify via netlist pinInfoMap for this designator
    rc, out, err = run(["easyeda", "sch", "netlist", "--doc", page_uuid, "--window", WIN], timeout=600, tag=f"netlist-{letter}")
    d = parse(out)
    arts = (d or {}).get("artifacts") or []
    verified = {}
    if arts and arts[0].get("path"):
        t = open(arts[0]["path"], encoding="utf-8", errors="replace").read()
        j = t.find('{'); dd, _ = json.JSONDecoder().raw_decode(t[j:])
        for cid, c in (dd.get("components") or {}).items():
            ds2 = (c.get("props") or {}).get("Designator") or cid
            if ds2 == des:
                for pn, info in (c.get("pinInfoMap") or {}).items():
                    verified[str(pn)] = (info.get("net") if isinstance(info, dict) else info) or ""
                break
    mism = []
    for idx, net in enumerate(nets):
        got = verified.get(str(idx + 1), "<missing>")
        if got != net: mism.append((idx + 1, net, got))
    allok = (len(mism) == 0 and all(c["ok"] for c in conns))
    log(f" group {letter}: conns ok={sum(1 for c in conns if c['ok'])}/{len(nets)} verified-mismatch={mism} ALL={'OK' if allok else 'CHECK'}")
    return {"letter": letter, "ok": allok, "page": page_uuid, "des": des, "uid": uid, "spec": spec,
            "nets": nets, "conns": conns, "mismatch": mism, "verified": verified}

def main():
    plan = json.load(open(os.path.join(OUTDIR, "io_plan.json"), encoding="utf-8"))
    only = sys.argv[1].split(",") if len(sys.argv) > 1 else None
    results = []
    # A group reuses the probe page already created + part placed (pins 1 and 16 already connected)
    for g in plan["groups"]:
        if only and g["letter"] not in only: continue
        existing = "ac7e99d7971896f6" if g["letter"] == "A" else None
        ex_des = "IO_A_ADDR" if g["letter"] == "A" else None
        r = do_group(g, page_uuid_existing=existing, existing_des=ex_des)
        results.append(r)
        json.dump(results, open(os.path.join(OUTDIR, "place_io_groups_result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log("PLACE-IO-DONE", [(r["letter"], r.get("ok")) for r in results])

if __name__ == "__main__":
    main()
