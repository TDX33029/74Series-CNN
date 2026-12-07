# -*- coding: utf-8 -*-
"""Generate per-group ModelSim DUTs from the SAME strict netlists as the joint DUT.

Why a separate generator and not a hand-trimmed copy:
  The user requirement is "必须使用严格的网表进行仿真" -- every board model must
  come from the 2026-12-06 official-bridge Protel2 export, not from a
  re-typed or re-derived netlist.  This script therefore reads
  ``Simulation4/work/merged_72.json`` (which IS that export, merged) and only
  *selects* a subset of components.  No connectivity is invented.

Group -> module mapping (user requirement 2026-12-07):
  B01/B02/B03/B11/B12  <- project 74CNN-BRD
  B04R                 <- project 74CNN-BRD-1129
  B05..B10             <- their own split projects

Boundary nets (nets shared with a group outside the selection) are lifted to
module ports, so each group can be simulated standalone and also instantiated
inside the joint top.

Usage:
  python gen_group_duts.py            # all groups + joint facade
  python gen_group_duts.py B05 B06    # selected groups
"""
import csv
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SIM5 = os.path.dirname(HERE)
ROOT = os.path.dirname(SIM5)
SIM = os.path.join(ROOT, "Simulation")
PROJ = os.path.join(ROOT, "Cache", "CNN_74xx_System")
OUTDIR = os.path.join(SIM5, "rtl")
INITDIR = os.path.join(OUTDIR, "init")
MERGED = os.path.join(ROOT, "Simulation4", "work", "merged_72.json")
PARTTYPE_FIX = os.path.join(ROOT, "Simulation4", "work", "parttype_fix.json")
PORTMAP = os.path.join(SIM, "eda_export", "tb_port_map.json")
NAMEMAP = os.path.join(ROOT, "Simulation4", "work", "net_name_map.json")
MODEL_PORTS_PATH = os.path.join(SIM, "rtl", "model_ports.json")

os.makedirs(OUTDIR, exist_ok=True)
os.makedirs(INITDIR, exist_ok=True)

# ---- same constants as Simulation4/work/gen_current_dut.py ------------------
MODEL_PORTS = json.load(open(MODEL_PORTS_PATH, encoding="utf-8"))
MODEL_PORTS["Memory_EEPROM:28C256"] = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12,
                                       13, 15, 16, 17, 18, 19, 20, 21, 22, 23,
                                       24, 25, 26, 27]
MODEL_PORTS["74xx:74HC86"] = [1, 2, 3, 4, 5, 6, 8, 9, 10, 11, 12, 13]

CLASS2MODEL = {
    "74HC00": "74xx:74HC00", "74HC02": "74xx:74HC02", "74HC04": "74xx:74HC04",
    "74HC08": "74xx:74HC08", "74HC32": "74xx:74HC32", "74HC74": "74xx:74HC74",
    "74HCT273": "74xx:74HCT273", "74HCT574": "74xx:74HCT574",
    "74HC161": "74xx:74HC161", "74HC157": "74xx:74HC157",
    "74HCT541": "74xx:74HCT541", "74HC245": "74xx:74HC245",
    "74HCT245": "74xx:74HCT245", "74HC138": "74xx:74HC138",
    "74HC238": "74xx:74HC238", "74HC148": "74xx:74LS148",
    "74HC283": "74xx:74HC283", "74HC85": "74xx:74HC85",
    "74HC688": "74xx:74HC688",
    "27C512": "Memory_EPROM:27C512", "62256": "Memory_RAM:CY62256-70PC",
    "6264": "Memory_RAM:HY6264AxP", "28C256": "Memory_EEPROM:28C256",
    "74HC86": "74xx:74HC86",
}

MEM_OVERRIDE = {
    ("B04R_CONV1-4", "U28"):  "model/lut/lut_lo.bin",
    ("B04R_CONV1-4", "U44"):  "model/lut/lut_hi.bin",
    ("B04R_CONV1-4", "U29"):  "model/lut/lut_lo.bin",
    ("B04R_CONV1-4", "U30"):  "model/lut/lut_hi.bin",
    ("B04R_CONV1-5", "U17"):  "model/lut/lut_lo.bin",
    ("B04R_CONV1-5", "U18"):  "model/lut/lut_hi.bin",
    ("B04R_CONV1-5", "U19"):  "model/lut/lut_lo.bin",
    ("B04R_CONV1-5", "U6"):   "model/lut/lut_hi.bin",
    ("B04R_CONV1-9", "U102"): "model/microcode/c1_rom1.bin",
    ("B04R_CONV1-9", "U103"): "model/microcode/c1_rom2.bin",
    ("B13_LUT_REF",  "U11001"): "model/lut/lut_lo.bin",
    ("B13_LUT_REF",  "U11002"): "model/lut/lut_hi.bin",
    ("B13A-1_LUT",   "U11001"): "model/lut/lut_lo.bin",
    ("B13A-1_LUT",   "U11002"): "model/lut/lut_hi.bin",
}

_PT_FIX = {}
if os.path.exists(PARTTYPE_FIX):
    for _f in json.load(open(PARTTYPE_FIX, encoding="utf-8"))["fixes"]:
        _PT_FIX[(_f["board"], _f["ref"])] = _f["authority"]

# group -> board-name prefix
GROUPS = [
    ("B01", ("B01A",), "74CNN-BRD"),
    ("B02", ("B02A",), "74CNN-BRD"),
    ("B03", ("B03A",), "74CNN-BRD"),
    ("B04", ("B04R",), "74CNN-BRD-1129"),
    ("B05", ("B05A",), "B05A_POOL1"),
    ("B06", ("B06A",), "B06A_CONV2"),
    ("B07", ("B07A",), "B07A_POOL2"),
    ("B08", ("B08A",), "B08A_FC1"),
    ("B09", ("B09A",), "B09A_FC2"),
    ("B10", ("B10A",), "B10A_ARGMAX"),
    ("B11", ("B11A",), "74CNN-BRD"),
    ("B12", ("B12A",), "74CNN-BRD"),
]
GROUP_BY_NAME = {g[0]: g for g in GROUPS}


def logic_class(parttype):
    pt = (parttype or "").upper()
    for key in sorted(CLASS2MODEL, key=len, reverse=True):
        if key.upper() in pt:
            return key
    # 8 MHz can oscillator on B12: parttype "ACH-8.000MHZ-EK"
    if "ACH-" in pt or "ASE" in pt or "OSC" in pt:
        return "OSC"
    return None


def model_dirs(full):
    """Port direction sets from the model source (input/output/inout pin nums)."""
    import re as _re
    path = os.path.join(SIM5, "rtl", "models_eda.v")
    if not os.path.exists(path):
        path = os.path.join(ROOT, "Simulation4", "rtl_eda", "models_eda.v")
    src = open(path, encoding="utf-8", errors="replace").read()
    name = "m_" + full.replace(":", "_").replace("-", "_")
    m = _re.search(r"module\s+%s\s*\(([^)]*)\);(.*?)endmodule"
                   % _re.escape(name), src, _re.S)
    if not m:
        return None
    ports = [p.strip() for p in m.group(1).split(",")]
    body = m.group(2)
    kind_of = {}
    for kind in ("input", "output", "inout"):
        for blk in _re.finditer(r"\b%s\b([^;]*);" % kind, body):
            for tok in _re.findall(r"\bp\d+\b", blk.group(1)):
                kind_of[tok] = kind
    return ({int(p[1:]) for p in ports if kind_of.get(p) == "input"},
            {int(p[1:]) for p in ports if kind_of.get(p) == "output"},
            {int(p[1:]) for p in ports if kind_of.get(p) == "inout"})


def ident(net_key, name_map=None):
    """Net key -> legal Verilog identifier.

    ``net_name_map.json`` holds human-readable aliases that still contain '/'
    (e.g. "/B01_S01_Supervisor/ACCEPT_A"), so the alias must be sanitised too.
    """
    alias = name_map.get(net_key) if name_map else None
    if alias:
        s = alias
    elif net_key.startswith("G::"):
        s = net_key[3:]
    else:
        s = net_key
    s = s.strip("/").replace("/", "_")
    s = re.sub(r"[^A-Za-z0-9_]", "_", s)
    s = re.sub(r"_+", "_", s).strip("_")
    if not s:
        return ""
    # Verilog identifiers must start with a letter (or _), never a digit or '+'
    if not s[0].isalpha():
        s = "N_" + s
    return s


def gen_group(gn, merged, portmap, name_map):
    """Emit one flat structural module for group ``gn``."""
    comps, nets, pin2net = merged["comps"], merged["nets"], merged["pins"]
    prefixes, source_project = GROUP_BY_NAME[gn][1], GROUP_BY_NAME[gn][2]

    sel = {r: c for r, c in comps.items()
           if any(c["board"].startswith(p) for p in prefixes)}
    if not sel:
        raise SystemExit("group %s selected 0 components" % gn)

    # ---- decide which nets are boundary (touch a board outside the group) ----
    boards = {c["board"] for c in sel.values()}
    net_groups = {}
    for bp, key in pin2net.items():
        b = bp.split("|", 1)[0]
        net_groups.setdefault(key, set()).add(b in boards)
    boundary = {k for k, flags in net_groups.items() if len(flags) > 1}

    # nets that only exist inside the group
    internal = {k for k, flags in net_groups.items() if flags == {True}}

    ref_pins = {}
    for bp, key in pin2net.items():
        b, rp = bp.split("|", 1)
        if b not in boards:
            continue
        ref, pin = rp.rsplit(".", 1)
        ref_pins.setdefault("%s|%s" % (b, ref), {})[pin] = key

    used, used_idents, seen = {}, {}, set()

    def ident_of(k):
        if k not in used_idents:
            i = ident(k, name_map) or ("N_" + str(len(used_idents)))
            base, n = i, 2
            while i in seen:
                i = "%s_%d" % (base, n)
                n += 1
            seen.add(i)
            used_idents[k] = i
        return used_idents[k]

    # Power rails are folded to 1'b1 / 1'b0 at the use sites -- they must
    # never become module ports (and "+5V" is not even a legal identifier).
    RAILS = {"G::+5V", "G::+3V3", "G::GND", "G::+VLED", "G::VLED", "G::_VLED"}

    # ---- which nets does this group itself DRIVE? -------------------------
    # A boundary net that some in-group output pin drives is an OUTPUT of this
    # group; if nothing in the group drives it, the group only consumes it and
    # the testbench must hold it at a defined level.  Without this split, a
    # purely combinational board (B12) leaves its inputs floating and every
    # downstream node collapses to X -- which looks like a netlist defect but
    # is really a testbench artefact.
    driven_by_group = set()
    for ref, c in sel.items():
        pt = _PT_FIX.get((c["board"], c["ref"]), c["parttype"])
        cls = logic_class(pt)
        if not cls or cls == "OSC":
            if cls == "OSC":
                out = ref_pins.get(ref, {}).get("5")
                if out:
                    driven_by_group.add(out)
            continue
        full = CLASS2MODEL.get(cls)
        if not full:
            continue
        dirs = model_dirs(full)
        if dirs is None:
            continue
        out_pins = dirs[1]
        for pin, netkey in ref_pins.get(ref, {}).items():
            if pin.isdigit() and int(pin) in out_pins:
                driven_by_group.add(netkey)

    # boundary + tb ports become module ports
    tb_ports = {v: k for k, v in portmap.items()}
    ports_out = []          # (name, dir, netkey)
    for k in sorted(boundary - RAILS):
        direction = "output" if k in driven_by_group else "input"
        ports_out.append((ident_of(k), direction, k))
    for netkey, pname in tb_ports.items():
        if netkey in nets and netkey not in boundary and netkey not in RAILS:
            if pname.startswith(("H_A", "H_MEM_SEL", "H_LOAD", "START",
                                 "RESET", "LOAD_EN")):
                ports_out.append((ident_of(netkey), "input", netkey))
            elif pname.startswith("H_D"):
                ports_out.append((ident_of(netkey), "inout", netkey))
            else:
                ports_out.append((ident_of(netkey), "output", netkey))

    # de-duplicate port names (a boundary net and a tb net can map to the same
    # identifier after sanitising) and make sure every name is a legal ident
    _seen_ports, _uniq = set(), []
    for nm, d, k in ports_out:
        if nm in _seen_ports:
            continue
        _seen_ports.add(nm)
        _uniq.append((nm, d, k))
    ports_out = _uniq

    def expr(k):
        if k in ("G::+5V", "G::+3V3"):
            return "1'b1"
        if k == "G::GND":
            return "1'b0"
        if k in ("G::+VLED", "G::VLED", "G::_VLED"):
            return "1'b1"          # +VLED rail: digital model ties it high
        return ident_of(k)

    skip = {"led": 0, "q": 0, "conn": 0, "other": 0}
    inst_lines, pull_lines, map_rows = [], [], []

    for ref in sorted(sel, key=lambda r: (sel[r]["board"], len(r), r)):
        c = sel[ref]
        pt = _PT_FIX.get((c["board"], c["ref"]), c["parttype"])
        pins = ref_pins.get(ref, {})
        cls = logic_class(pt)
        if cls is None:
            up = (pt or "").upper()
            if up.startswith("LED") or "HLMP" in up:
                skip["led"] += 1
            elif c["ref"].startswith("Q"):
                skip["q"] += 1
            elif c["ref"].startswith("J") or "CONN" in up or "X6522" in up:
                skip["conn"] += 1
            else:
                skip["other"] += 1
            continue

        if cls == "OSC":
            en, out = pins.get("1"), pins.get("5")
            if not en or not out:
                continue
            safe = re.sub(r"[^A-Za-z0-9_]", "_", ref)
            inst_lines.append("  m_Osc_ACH %s (.p1(%s), .p5(%s));"
                              % (safe, expr(en), expr(out)))
            map_rows.append([ref, "OSC", pt, c["board"]])
            continue

        full = CLASS2MODEL[cls]
        plist = MODEL_PORTS.get(full)
        if plist is None:
            continue
        dirs = model_dirs(full) if full != "OSC" else None
        conns = []
        for pn in plist:
            net = pins.get(str(pn))
            if net is None or "UNCONNECTED" in (net or ""):
                continue
            if dirs is not None and pn in dirs[1] and net in ("G::+5V", "G::+3V3", "G::GND"):
                continue
            conns.append(".p%d(%s)" % (pn, expr(net)))
        param = ""
        if cls in ("27C512", "62256", "6264", "28C256"):
            bare = c["ref"]
            src = MEM_OVERRIDE.get((c["board"], bare), "")
            init = None
            if src:
                base = os.path.splitext(os.path.basename(src))[0] + ".hex"
                s = os.path.join(ROOT, src)
                if os.path.exists(s):
                    shutil.copyfile(s, os.path.join(INITDIR, base))
                    init = "init/" + base
            if init:
                param = ' #(.INIT("%s"))' % init
        mod = "m_" + full.replace(":", "_").replace("-", "_")
        safe = re.sub(r"[^A-Za-z0-9_]", "_", ref)
        inst_lines.append("  %s%s %s (%s);" % (mod, param, safe, ", ".join(conns)))
        map_rows.append([ref, full, pt, c["board"]])

    # ---- wires for nets that are neither ports nor rails ----
    port_nets = {k for _, _, k in ports_out}
    wire_lines = []
    for k in sorted(internal, key=lambda x: ident_of(x)):
        if k in port_nets or k in RAILS:
            continue
        wire_lines.append("  wire %s;" % ident_of(k))

    lines = [
        "// ---------------------------------------------------------------------------",
        "// %s  --  flat structural model generated from the STRICT Protel2 netlists" % gn,
        "//   source project : %s" % source_project,
        "//   netlist export : netlists/20261206-031426-B05-B10-latest (official bridge)",
        "//   boards         : %d" % len(boards),
        "//   components     : %d logic instances" % len(inst_lines),
        "//   boundary nets  : %d (lifted to module ports)" % len(boundary),
        "// generated by Simulation5/work/gen_group_duts.py -- do not edit by hand",
        "// ---------------------------------------------------------------------------",
        "`timescale 1ns/1ps",
        "",
        "module %s_dut(" % gn.lower(),
    ]
    plist = []
    for name, direction, _ in ports_out:
        plist.append("  %-6s %s," % (direction, name))
    plist[-1] = plist[-1].rstrip(",")
    lines += plist + [");", ""]

    if wire_lines:
        lines += ["  // ---- internal nets ----"] + wire_lines + [""]
    lines += ["  // ---- logic instances ----"] + inst_lines + [""]
    if pull_lines:
        lines += ["  // ---- pull / series resistors ----"] + pull_lines + [""]
    lines += ["endmodule", ""]

    path = os.path.join(OUTDIR, "%s_dut.v" % gn.lower())
    open(path, "w", encoding="utf-8", newline="\n").write("\n".join(lines))

    # boundary report (for the verification report)
    binfo = {"group": gn, "project": source_project, "boards": sorted(boards),
             "instances": len(inst_lines), "boundary_nets": len(boundary),
             "internal_nets": len(internal), "skipped": skip,
             "ports": [{"name": n, "dir": d, "net": k} for n, d, k in ports_out]}
    print("%-5s %-58s inst=%-4d ports=%-4d boundary=%-4d internal=%d"
          % (gn, source_project, len(inst_lines), len(ports_out),
             len(boundary), len(internal)))
    return binfo


def main():
    which = [a for a in sys.argv[1:] if not a.startswith("-")]
    merged = json.load(open(MERGED, encoding="utf-8"))
    portmap = json.load(open(PORTMAP, encoding="utf-8"))
    name_map = {}
    if os.path.exists(NAMEMAP):
        name_map = json.load(open(NAMEMAP, encoding="utf-8"))

    out = []
    for g in GROUPS:
        if which and g[0] not in which:
            continue
        out.append(gen_group(g[0], merged, portmap, name_map))

    manifest = os.path.join(SIM5, "work", "group_manifest.json")
    json.dump(out, open(manifest, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("wrote", manifest)


if __name__ == "__main__":
    main()
