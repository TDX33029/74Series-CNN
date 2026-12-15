import zipfile, json, collections, os, re, sys

ORIG = "第二次仿真通过-261114-1511.epro2"
CUR = "74CNN-BRD-CONN_before_pagename_20261215.epro2"

def load_epru(path):
    z = zipfile.ZipFile(path)
    name = [n for n in z.namelist() if n.endswith(".epru")][0]
    return z.read(name).decode("utf-8", errors="replace")

def heads(raw):
    out = []
    for line in raw.split("\n"):
        if "DOCHEAD" not in line: continue
        try:
            out.append(json.loads(line.split("||", 1)[1].rstrip("|").strip()))
        except Exception:
            pass
    return out

def records_under(raw, uuid):
    """Return list of record dicts belonging to the doc with given uuid (until next DOCHEAD)."""
    lines = raw.split("\n")
    recs = []
    inside = False
    for line in lines:
        if "DOCHEAD" in line:
            try:
                d = json.loads(line.split("||", 1)[1].rstrip("|").strip())
            except Exception:
                inside = False; continue
            inside = (d.get("uuid") == uuid)
            continue
        if inside and "||" in line:
            try:
                typ = json.loads(line.split("||", 1)[0])
                data = json.loads(line.split("||", 1)[1].rstrip("|").strip())
                recs.append((typ.get("type"), typ.get("id"), data))
            except Exception:
                pass
    return recs

orig_raw = load_epru(ORIG)
cur_raw = load_epru(CUR)
oh = heads(orig_raw); ch = heads(cur_raw)
print(f"orig heads={len(oh)} cur heads={len(ch)}")
print("orig docTypes:", dict(collections.Counter(d.get('docType') for d in oh)))
print("cur  docTypes:", dict(collections.Counter(d.get('docType') for d in ch)))

orig_pcbs = [d for d in oh if d.get("docType") == "PCB"]
orig_boards = [d for d in oh if d.get("docType") == "BOARD"]
print(f"orig PCBs={len(orig_pcbs)} boards={len(orig_boards)}")
# connector devices in orig: DEVICE docs whose name matches X6522WV-2x32H (64p) or 60P parts
devs = []
for d in oh:
    if d.get("docType") != "DEVICE": continue
    pass
# DEVICE titles are in records; scan raw for X6522WV occurrences
print("X6522WV occurrences orig:", orig_raw.count("X6522WV"), "cur:", cur_raw.count("X6522WV"))
# find DEVICE heads and their NAME records
device_names = {}
for d in oh:
    if d.get("docType") == "DEVICE":
        for typ, rid, data in records_under(orig_raw, d["uuid"]):
            if typ == "ATTR" and (data.get("key") in ("Name", "name")):
                device_names[d["uuid"]] = data.get("value")
            if typ == "NAME":
                device_names[d["uuid"]] = data.get("name") or data
print("orig devices named:", sum(1 for v in device_names.values() if v))
# count connector instances in orig PCB docs: COMPONENT records referencing footprint? Instead count sch parts
# Simpler: count occurrences of designator-like connector names in orig schematic pages via ATTRIBUTE Designator records is heavy.
# Present: PCB docs list titles (from records: TITLE/NAME?)
for d in orig_pcbs[:5]:
    recs = records_under(orig_raw, d["uuid"])
    kinds = collections.Counter(t for t, _, _ in recs)
    print(" PCB", d["uuid"], "records:", sum(kinds.values()), dict(list(kinds.items())[:8]))

# current: count 64p instances from conn_check2 (live) is authoritative for current.
cur_report = json.load(open(r".work_conn_20261213/io50/conn_check2.json", encoding="utf-8"))
n64 = sum(1 for pg in cur_report for des, nm, fp in pg["parts"] if "X6522WV-2x32H" in nm)
print("current 64p X6522WV instances (live):", n64)
# orig: count schematic PART records of that device: each placed instance is a COMPONENT record in some SCH_PAGE doc.
# We approximate by counting primitive component creates referencing the device uuid(s) of X6522WV.
xdev = [u for u, n in device_names.items() if n and "X6522WV" in str(n)]
print("orig X6522WV device uuids:", xdev)
cnt = 0
for d in oh:
    if d.get("docType") != "SCH_PAGE": continue
    pass
# count in raw: '"deviceUuid":"<u>"' style keys vary; count bare uuid occurrences
for u in xdev:
    print(" uuid occurrences in orig epru:", u, orig_raw.count(u))
print("AUDIT-DONE")
