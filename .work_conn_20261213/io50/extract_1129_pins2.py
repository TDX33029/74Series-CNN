import zipfile, json, collections

def load_docs(zippath):
    z = zipfile.ZipFile(zippath)
    name = [n for n in z.namelist() if n.endswith(".epru")][0]
    raw = z.read(name).decode("utf-8", errors="replace")
    docs = {}
    cur = None
    for line in raw.split("\n"):
        if "DOCHEAD" in line:
            cur = None
            try:
                d = json.loads(line.split("||", 1)[1].rstrip("|").strip())
            except Exception:
                continue
            cur = d["uuid"]
            docs[cur] = {"head": d, "recs": []}
            continue
        if cur is None or "||" not in line: continue
        try:
            typ = json.loads(line.split("||", 1)[0])
            data = json.loads(line.split("||", 1)[1].rstrip("|").strip())
        except Exception:
            continue
        docs[cur]["recs"].append((typ.get("type"), typ.get("id"), data))
    return docs

def meta(d):
    for t, rid, data in d["recs"]:
        if t == "META": return data
    return {}

src = load_docs("BACKUP_74CNN_1129_20261129/74CNN-BRD-1129_2026-11-29-19-44-17.zip")
XDEV = "616d0547bc2cd3c3"

# symbol pin map: PIN id -> (num attr, name attr)
sym = src["edbade8ffe474c50"]
pin_num = {}
for t, rid, data in sym["recs"]:
    if t == "ATTR" and data.get("parentId") and data.get("key") in ("Pin Number", "Pin Name", "Number", "pinNumber"):
        pin_num[data["parentId"]] = data.get("value")
print("symbol pins with Number:", len(pin_num), "sample:", list(pin_num.items())[:5])
# dump all ATTR keys on a pin parent
sample_pin = next(iter(pin_num), None)
if sample_pin:
    ks = [data.get("key") for t, rid, data in sym["recs"] if t == "ATTR" and data.get("parentId") == sample_pin]
    print(" pin attr keys:", ks)

sch2bt = {}
for u, d in src.items():
    if d["head"].get("docType") == "SCH":
        m = meta(d); bu = m.get("board")
        sch2bt[u] = (meta(src[bu]).get("title") or "") if bu in src else (m.get("title") or "")
page2sch = {}
for u, d in src.items():
    if d["head"].get("docType") != "SCH_PAGE": continue
    m = meta(d)
    for k in ("parent", "schematic", "schUuid", "parentSchematicUuid"):
        if m.get(k) in sch2bt:
            page2sch[u] = m[k]; break

out = {}
for pu, d in src.items():
    if d["head"].get("docType") != "SCH_PAGE": continue
    board = sch2bt.get(page2sch.get(pu), "?")
    attrs = collections.defaultdict(dict)
    for t, rid, data in d["recs"]:
        if t == "ATTR" and data.get("parentId"):
            attrs[data["parentId"]][data.get("key")] = data.get("value")
    comps = {}
    for t, rid, data in d["recs"]:
        if t == "COMPONENT":
            comps[rid] = data
    # wires: LINE group -> wire id ; wire net attr?
    wire_net = {}
    for t, rid, data in d["recs"]:
        if t == "ATTR" and data.get("parentId") in comps:
            pass
    # net names: ATTR key Name on WIRE ids
    wire_ids = set(rid for t, rid, data in d["recs"] if t == "WIRE")
    for t, rid, data in d["recs"]:
        if t == "ATTR" and data.get("parentId") in wire_ids and data.get("key") == "Name":
            wire_net[data["parentId"]] = data.get("value")
    lines_of = collections.defaultdict(list)
    for t, rid, data in d["recs"]:
        if t == "LINE" and data.get("lineGroup"):
            lines_of[data["lineGroup"]].append(data)
    # pin positions in symbol (local) -> placed: comp x,y + rotation/mirror
    sym_pins = {}
    for t, rid, data in sym["recs"]:
        if t == "PIN":
            sym_pins[rid] = data
    for cid, cdata in comps.items():
        a = attrs.get(cid, {})
        if a.get("Device") != XDEV: continue
        des = a.get("Designator") or "?"
        cx, cy = float(cdata.get("x") or 0), float(cdata.get("y") or 0)
        rot = cdata.get("rotation") or 0
        mir = cdata.get("isMirror") or False
        pin_nets = {}
        for pid, pdata in sym_pins.items():
            num = pin_num.get(pid)
            if num is None: continue
            lx, ly = float(pdata.get("x") or 0), float(pdata.get("y") or 0)
            # rotation 0/90/180/270 around comp origin, mirror flips x (schematic y-up? keep simple: apply rot)
            import math
            th = math.radians(rot)
            rx = lx * math.cos(th) - ly * math.sin(th)
            ry = lx * math.sin(th) + ly * math.cos(th)
            if mir: rx = -rx
            px, py = cx + rx, cy + ry
            # find wire line endpoint at (px,py) within 1
            net = ""
            for wid, segs in lines_of.items():
                hit = False
                for s in segs:
                    for (ex, ey) in [(s.get("startX"), s.get("startY")), (s.get("endX"), s.get("endY"))]:
                        if ex is not None and abs(float(ex) - px) < 1.5 and abs(float(ey) - py) < 1.5:
                            hit = True; break
                    if hit: break
                if hit:
                    net = wire_net.get(wid, "")
                    break
            pin_nets[str(num)] = net
        out.setdefault(board, []).append({"designator": des, "pins": pin_nets})
        nn = sum(1 for v in pin_nets.values() if v)
        print(f"{board:22s} {des:12s} pins={len(pin_nets)} named={nn}")

json.dump(out, open(r".work_conn_20261213/io50/pins1129.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("EXTRACT-DONE boards:", len(out))
