"""Generate a flat structural Verilog DUT from the current 73-board post-repair
netlist (current_compat_model.json). Logic instances use unique refs
board__ref so split-board duplicate designators are safe.

Output: Simulation3/sim_current/rtl_eda/cnn74_top_eda.v
"""
import csv
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = r"D:/Document/tempPrj/74Series-CNN/Simulation"
PROJ = r"D:/Document/tempPrj/74Series-CNN/Cache/CNN_74xx_System"
OUTDIR = os.path.join(os.path.dirname(HERE), "rtl_eda")
os.makedirs(OUTDIR, exist_ok=True)
INITDIR = os.path.join(OUTDIR, "init")
os.makedirs(INITDIR, exist_ok=True)

MERGED = os.environ.get(
    "CNN74_MERGED",
    r"D:/Document/tempPrj/74Series-CNN/Simulation4/work/merged_72.json",
)
# 型号修正表 (2026-12-06)。拆分导出把 43 个门电路的 family 写错 (74HC04 <->
# 74HC08/74HC02, CD74HCT574 <-> CD74HC245)，引脚排列相同但方向相反，会让
# 结构性仿真出现输出并联。权威来源见 build_parttype_fix.py。
PARTTYPE_FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "parttype_fix.json")
_PT_FIX = {}
if os.path.exists(PARTTYPE_FIX):
    for _f in json.load(open(PARTTYPE_FIX, encoding="utf-8"))["fixes"]:
        _PT_FIX[(_f["board"], _f["ref"])] = _f["authority"]

PORTMAP = r"D:/Document/tempPrj/74Series-CNN/Simulation/eda_export/tb_port_map.json"
NAMEMAP = r"D:/Document/tempPrj/74Series-CNN/Simulation4/work/net_name_map.json"
MODEL_PORTS = json.load(open(os.path.join(SIM, "rtl", "model_ports.json"),
                             encoding="utf-8"))
# EDA-only models (see models_eda.v)
MODEL_PORTS["Memory_EEPROM:28C256"] = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12,
                                       13, 15, 16, 17, 18, 19, 20, 21, 22, 23,
                                       24, 25, 26, 27]
MODEL_PORTS["74xx:74HC86"] = [1, 2, 3, 4, 5, 6, 8, 9, 10, 11, 12, 13]

# The XOR3 sign-bit fix is now implemented in the EDA schematics (H1 fix,
# 74x86 U7186/U7187/U8186/U8187/U9186/U9187/U9288/U9289); the simulation-side
# ECO is therefore DISABLED by default.  Pass --eco to re-enable it (e.g. to
# simulate a netlist exported before the hardware fix).
APPLY_ECO = "--eco" in sys.argv

# class token -> KiCad model full name (models.v module set)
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

# Scheme-C ECO targets: ref -> (stage, msb A pin, msb B pin)
ECO_REFS = {
    "U7088": ("S12", "12", "11"), "U7092": ("S34", "12", "11"),
    "U8089": ("S12", "12", "11"), "U8093": ("S34", "12", "11"),
    "U9074": ("S12", "12", "11"), "U9078": ("S34", "12", "11"),
    "U9274": ("S12", "12", "11"), "U9278": ("S34", "12", "11"),
}


# 方向表: 由 models_eda.v 各模块的 input/output/inout 声明自动推导, 见
# model_dirs()。手写表曾把 74HC283 的 p14/p15 (A0/B0, 输入) 标成输出,
# 于是这两个脚接 GND 时被当成"悬空输出"丢掉连接, 模型输入悬空 -> X 传播。
def _parse_model_dirs(path):
    """models_eda.v 里每个 module 的 (input 脚, output 脚, inout 脚) 集合。

    必须先剥掉 // 与 /* */ 注释: 74HC688 的注释里写着
    "active-low output P=R=19", 未剥注释时 \boutput\b 会吃掉后面到下一个
    分号的整段 (`output P=R=19 ... wire [7:0] p = {...}`), 于是 p2/p4/p6/p8
    等输入脚被误判为输出 -> 伪造出 48 个 "多驱动" 网 (2026-12-06 实测)。
    """
    import re as _re
    with open(path, encoding="utf-8", errors="replace") as fh:
        txt = fh.read()
    # strip block comments first (they may contain newlines), then line comments
    txt = _re.sub(r"/\*.*?\*/", " ", txt, flags=_re.S)
    txt = _re.sub(r"//[^\n]*", " ", txt)
    table = {}
    for m in _re.finditer(r"module\s+(\w+)\s*\(([^)]*)\);(.*?)endmodule",
                          txt, _re.S):
        name, portlist, body = m.group(1), m.group(2), m.group(3)
        ports = [p.strip() for p in portlist.split(",")]
        kind_of = {}
        # `output reg [7:0] a, b` / `input [3:0] x` -> 只取标识符
        for d in _re.finditer(r"\b(input|output|inout)\b\s+([^;]+);", body):
            kind = d.group(1)
            decl = _re.sub(r"\b(reg|wire|logic|signed|unsigned)\b", " ", d.group(2))
            decl = _re.sub(r"\[[^\]]*\]", " ", decl)
            for tok in decl.split(","):
                tok = tok.strip()
                if tok in ports:
                    kind_of[tok] = kind
        table[name] = (
            {int(p[1:]) for p in ports if kind_of.get(p) == "input"},
            {int(p[1:]) for p in ports if kind_of.get(p) == "output"},
            {int(p[1:]) for p in ports if kind_of.get(p) == "inout"},
        )
    return table


_MODEL_TABLE = _parse_model_dirs(
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                 "rtl_eda", "models_eda.v"))


def model_dirs(full):
    """'74xx:74HC283' -> (input pins, drivable pins, inout pins); None if unknown."""
    mod = "m_" + full.replace(":", "_").replace("-", "_")
    got = _MODEL_TABLE.get(mod)
    if got is None:
        return None
    ins, outs, ios = got
    return ins, outs | ios, ios


def logic_class(parttype):
    up = parttype.upper()
    for tok in sorted(CLASS2MODEL, key=len, reverse=True):
        if tok in up:
            return tok
    if "ACH-" in up or "ASE" in up:
        return "OSC"
    return None


def ident(net_key, name_map=None):
    if net_key in ("G::+5V", "G::+3V3"):
        return None
    # prefer the matched KiCad net name so the testbenches' hierarchical
    # probes (dut._B01_S01_Supervisor_ST0, dut.MEM_nCE, ...) resolve
    if name_map:
        kn = name_map.get(net_key)
        if kn:
            name = re.sub(r"[^A-Za-z0-9_]", "_", kn)
            if name[0].isdigit():
                name = "N" + name
            return name
    if net_key.startswith("G::"):
        name = net_key[3:]
    else:
        # board-local ($-auto) net: qualify with the board name
        board, name = net_key.split("::", 1)
        board = re.sub(r"[^A-Za-z0-9_]", "_", board)
        name = board + "__" + name
    name = name.lstrip("/")
    name = re.sub(r"[^A-Za-z0-9_]", "_", name)
    if name[0].isdigit():
        name = "N" + name
    return name


def main():
    merged = json.load(open(MERGED, encoding="utf-8"))
    portmap = json.load(open(PORTMAP, encoding="utf-8"))
    comps = merged["comps"]
    nets = merged["nets"]
    pin2net = merged["pins"]          # "board|ref.pin" -> net key

    # build ref -> {pin: netkey} index (logic + R classes only, unique refs)
    ref_pins = {}
    for bp, key in pin2net.items():
        q, pin = bp.rsplit(".", 1)
        ref_pins.setdefault(q, {})[pin] = key

    # memory init map
    mem_init = {}
    with open(os.path.join(SIM, "analysis", "memories.csv"), encoding="utf-8-sig",
              newline="") as f:
        for row in csv.DictReader(f):
            mem_init[row["ref"]] = row["init_file"]

    # B04R and B13 use renumbered ROMs that are not in the legacy
    # analysis/memories.csv (which was keyed by the old single-board refs).
    # Map them explicitly by board+ref so the 73-board merge cannot collide.
    MEM_OVERRIDE = {
        ("B04R_CONV1-4", "U28"):  "model/lut/lut_lo.bin",   # P1 low
        ("B04R_CONV1-4", "U44"):  "model/lut/lut_hi.bin",   # P1 high
        ("B04R_CONV1-4", "U29"):  "model/lut/lut_lo.bin",   # P2 low
        ("B04R_CONV1-4", "U30"):  "model/lut/lut_hi.bin",   # P2 high
        ("B04R_CONV1-5", "U17"):  "model/lut/lut_lo.bin",   # P3 low
        ("B04R_CONV1-5", "U18"):  "model/lut/lut_hi.bin",   # P3 high
        ("B04R_CONV1-5", "U19"):  "model/lut/lut_lo.bin",   # P4 low
        ("B04R_CONV1-5", "U6"):   "model/lut/lut_hi.bin",   # P4 high
        ("B04R_CONV1-9", "U102"): "model/microcode/c1_rom1.bin",
        ("B04R_CONV1-9", "U103"): "model/microcode/c1_rom2.bin",
        ("B13_LUT_REF",  "U11001"): "model/lut/lut_lo.bin",
        ("B13_LUT_REF",  "U11002"): "model/lut/lut_hi.bin",
        ("B13A-1_LUT",   "U11001"): "model/lut/lut_lo.bin",
        ("B13A-1_LUT",   "U11002"): "model/lut/lut_hi.bin",
    }

    used_idents = {}
    name_map = {}
    if os.path.exists(NAMEMAP):
        name_map = json.load(open(NAMEMAP, encoding="utf-8"))
    seen_idents = set()
    for k in nets:
        i = ident(k, name_map)
        if not i:
            continue
        base = i
        n = 2
        while i in seen_idents:
            i = f"{base}_{n}"
            n += 1
        seen_idents.add(i)
        used_idents[k] = i

    # TB port override
    port_override = {}
    for port, netkey in portmap.items():
        port_override[netkey] = port

    def expr(netkey):
        if netkey in ("G::+5V", "G::+3V3"):
            return "1'b1"
        if netkey == "G::GND":
            return "1'b0"
        if netkey in port_override:
            return port_override[netkey]
        return used_idents[netkey]

    PORT_IN = sorted({port for net, port in port_override.items()
                      if port.startswith(("H_A", "H_MEM_SEL", "H_LOAD", "START", "RESET", "LOAD_EN"))
                      or port in ("IMAGE_DONE_N", "MODEL_DONE_N")})
    PORT_INOUT = sorted({port for net, port in port_override.items()
                         if port.startswith("H_D")})
    PORT_OUT = sorted({port for net, port in port_override.items()
                       if port in ("BUSY", "DONE", "RESULT_VALID", "ERROR",
                                   "IMAGE_READY", "MODEL_READY")
                       or port.startswith(("RESULT", "ERROR_CODE"))})

    lines = []
    map_rows = []
    used = set()

    def use(netkey):
        if netkey not in ("G::+5V", "G::+3V3", "G::GND"):
            used.add(netkey)

    skip_counts = {"led": 0, "q": 0, "c": 0, "conn": 0, "other": 0}
    inst_lines = []
    pull_lines = []
    eco_wires = []
    eco_assigns = []

    for ref in sorted(comps, key=lambda r: (comps[r]["board"], len(r), r)):
        c = comps[ref]
        pt = _PT_FIX.get((c["board"], c["ref"]), c["parttype"])
        pins = ref_pins.get(ref, {})
        cls = logic_class(pt)

        if cls is None:
            up = pt.upper()
            if up.startswith("LED") or "HLMP" in up:
                skip_counts["led"] += 1
            elif ref.startswith("Q"):
                skip_counts["q"] += 1
            elif ref.startswith("C"):
                skip_counts["c"] += 0          # EDA has no caps; keep counter 0
            elif "X6522" in up or ref.startswith("J") or "CONN" in up:
                skip_counts["conn"] += 1
            else:
                skip_counts["other"] += 1
                print(f"  skip {ref} ({pt[:30]})")
            continue

        if cls == "OSC":
            # X10001: EN=1 OUT=5, power 4/8 skipped
            en = pins.get("1")
            out = pins.get("5")
            if not en or not out:
                print(f"  !! {ref}: osc pins missing")
                continue
            use(en)
            use(out)
            safe = re.sub(r"[^A-Za-z0-9_]", "_", ref)
            inst_lines.append(f"  m_Osc_ACH {safe} (.p1({expr(en)}), .p5({expr(out)}));")
            map_rows.append([ref, "OSC", pt, c["board"]])
            continue

        full = CLASS2MODEL[cls]
        ports = MODEL_PORTS.get(full)
        if ports is None:
            print(f"  !! {ref}: no model for {full}")
            continue
        dirs = model_dirs(full) if full != "OSC" else None
        conns = []
        for pn in ports:
            net = pins.get(str(pn))
            if net is None or net.endswith("UNCONNECTED-") or "UNCONNECTED" in net:
                continue
            if dirs is not None and pn in dirs[1] and net in ("G::+5V", "G::+3V3", "G::GND"):
                # 纯输出脚挂电源常量 = 原理图里的未用输出, 丢弃连接,
                # 该输出在模型内成悬空 wire(未被读), 不影响在用通道。
                # 注意 dirs[1] 含 inout 脚(存储器数据口/245/541 口),
                # 那些脚挂电源时同样按未用处理。
                continue
            use(net)
            conns.append(f".p{pn}({expr(net)})")
        param = ""
        if cls in ("27C512", "62256", "6264"):
            bare_ref = ref.split("|")[-1].split("__")[-1]
            src = MEM_OVERRIDE.get((c["board"], bare_ref), mem_init.get(bare_ref, ""))
            if bare_ref == "U2001":
                s = os.path.join(SIM, "rtl", "init", "timing.hex")
                shutil.copyfile(s, os.path.join(INITDIR, "timing.hex"))
                init = "init/timing.hex"
            elif src and src.startswith("model/"):
                base = os.path.splitext(os.path.basename(src))[0] + ".hex"
                s = os.path.join(PROJ, os.path.dirname(src), base)
                d = os.path.join(INITDIR, base)
                if os.path.exists(s):
                    shutil.copyfile(s, d)
                    init = f"init/{base}"
                else:
                    print(f"  !! {ref}: init image missing {s}")
                    init = None
            else:
                init = None
            if init:
                param = f' #(.INIT("{init}"))'
            else:
                print(f"  !! {ref}: no INIT (mem zeros)")
        mod = "m_" + full.replace(":", "_").replace("-", "_")
        safe = re.sub(r"[^A-Za-z0-9_]", "_", ref)
        inst_lines.append(f"  {mod}{param} {safe} (" + ", ".join(conns) + ");")
        map_rows.append([ref, full, pt, c["board"]])

        # Scheme-C ECO bookkeeping (only when simulating pre-fix hardware)
        if APPLY_ECO and ref in ECO_REFS:
            stage, a4, b4 = ECO_REFS[ref]
            p9 = pins.get("9")
            pa = pins.get(a4)
            pb = pins.get(b4)
            if p9 and pa and pb:
                eco_wires.append((ref, stage, expr(p9), expr(pa), expr(pb)))

    # net -> [(ref,pin)] for classifying resistor roles
    net_members = {}
    for ref, pm in ref_pins.items():
        for pin, key in pm.items():
            net_members.setdefault(key, []).append((ref, pin))

    VLED_RAILS = {"G::+VLED", "G::VLED", "G::_VLED", "_VLED", "+VLED", "VLED"}

    def touches_led_or_qbase(key):
        """True if the net is an LED anode/cathode or a transistor base/collector.

        Transistors and LEDs are deliberately not modelled (digital-only DUT),
        so resistors that only serve an LED or a Q base must not be converted
        into a logic assign: their other side is a floating AUTO_* node.
        """
        for ref, pin in net_members.get(key, []):
            bare = ref.split("|")[-1].split("__")[-1].upper()
            if bare.startswith("Q") and pin in ("1", "3"):
                return True
            if bare.startswith("D") or bare.startswith("LED"):
                return True
        return False

    # resistors: pull or series (skip LED-chain resistors touching +VLED).
    # NOTE: R/RP refs are NOT globally unique (same designator reused on many
    # boards), so iterate (board, ref) pairs from the board-qualified pins.
    bp_pins = {}
    for bp, key in pin2net.items():
        b, rp = bp.split("|", 1)
        ref, pin = rp.rsplit(".", 1)
        bp_pins.setdefault((b, ref), {})[pin] = key
    for (board, ref) in sorted(bp_pins, key=lambda x: (x[0], len(x[1]), x[1])):
        qref = "%s|%s" % (board, ref)
        c = comps.get(qref)
        if not c:
            continue
        bare_ref = ref.split("|")[-1].split("__")[-1]
        pt = _PT_FIX.get((c["board"], c["ref"]), c["parttype"]).upper()
        if not bare_ref.startswith("R"):
            continue
        pins = bp_pins[(board, ref)]
        a, b = pins.get("1"), pins.get("2")
        if not a or not b:
            continue
        if "+VLED" in (a, b):
            skip_counts["led"] += 1
            continue
        ra, rb = a in ("G::+5V", "G::+3V3", "G::GND"), b in ("G::+5V", "G::+3V3", "G::GND")
        if ra and rb:
            continue
        if a in VLED_RAILS or b in VLED_RAILS:
            sig = b if a in VLED_RAILS else a
            if touches_led_or_qbase(sig):
                skip_counts["led"] += 1
                continue
            use(sig)
            pull_lines.append(f"  pullup ({expr(sig)});   // {ref} {c['parttype']}")
            map_rows.append([qref, "pull", f"+VLED->{sig}", c["board"]])
            continue
        if ra or rb:
            rail, sig = (a, b) if ra else (b, a)
            if touches_led_or_qbase(sig):
                skip_counts["led"] += 1
                continue
            use(sig)
            prim = "pullup" if rail in ("G::+5V", "G::+3V3") else "pulldown"
            pull_lines.append(f"  {prim} ({expr(sig)});   // {ref} {c['parttype']}")
            map_rows.append([qref, "pull", f"{rail}->{sig}", c["board"]])
            continue
        if touches_led_or_qbase(a) or touches_led_or_qbase(b):
            # base resistor or LED-chain resistor: Q/LED models are omitted.
            skip_counts["led"] += 1
            continue
        else:
            # series resistor between a global net and a board-local $-net =
            # LED/status tap (transistor base etc.): no logic role.  The base
            # $-net is undriven once the (skipped) transistor is removed, and
            # the assign forms an X-loop that poisons shared buses.
            def is_local_dollar(key):
                return "::" in key and key.split("::", 1)[1].startswith("$")
            if is_local_dollar(a) or is_local_dollar(b):
                skip_counts["led"] += 1
                continue
            use(a)
            use(b)
            # A series resistor is passive; drive the non-global side from the
            # global side.  The old b=a assumption created false drivers on
            # shared global nets whenever the resistor pin order was reversed.
            if b.startswith("G::") and not a.startswith("G::"):
                a, b = b, a
            if a.startswith("G::") and b.startswith("G::"):
                skip_counts["led"] += 1
                continue
            pull_lines.append(f"  assign {expr(b)} = {expr(a)};   // {ref} {c['parttype']} series")
            map_rows.append([qref, "series", f"{a}->{b}", c["board"]])

    # ECO: rename the S12_16/S34_16 net driven by each adder's C4, then XOR3
    eco_header = ["  // SCHEME_C_ECO: bit16 = sign(XOR3) instead of C4 (hardware gap H1)"]
    for ref, stage, s_net, pa, pb in eco_wires:
        base = s_net
        c4 = base + "_C4_eco"
        # rename usage: replace the net ident in the whole instance section
        old_ident = expr_from_ident(base)
        eco_header.append(f"  wire {c4};")
        eco_header.append(f"  assign {base} = {pa} ^ {pb} ^ {c4};")
        eco_renames.append((old_ident, c4))
    # (applied textually after assembly)

    header = [
        "// Generated by gen_eda_dut.py - do not edit by hand.",
        "// Flat structural model of the current 73-board 74CNN-BRD EasyEDA system.",
        "// Source: Simulation4/work/merged_72.json (72 boards, B13 excluded, B06 gap patched)",
        "// merged by global net name (backplane = same-name join).",
        "`timescale 1ns/1ps",
        "",
        "module cnn74_top(",
    ]
    pl = []
    for p in PORT_IN:
        pl.append(f"  input  {p},")
    for p in PORT_INOUT:
        pl.append(f"  inout  {p},")
    for p in PORT_OUT:
        pl.append(f"  output {p},")
    header[-1] = header[-1].rstrip(",") if False else header[-1]
    # fix trailing comma on last port
    pl[-1] = pl[-1].rstrip(",")
    header += pl + [");", ""]

    body = []
    body += ["  // ---- power rails ----",
             "  // +5V/+3V3/GND are folded into 1'b1/1'b0 at the use sites.", ""]
    for k in sorted(used):
        if k in VLED_RAILS and k not in port_override:
            body.append(f"  assign {expr(k)} = 1'b1;   // +VLED sim rail")
    if any(k in VLED_RAILS and k not in port_override for k in used):
        body.append("")
    body += ["  // ---- pull/series resistors ----"] + pull_lines + [""]
    if APPLY_ECO:
        body += ["  // ---- Scheme-C ECO ----"] + eco_header + [""]
    # fitted JP10001 1-2 shunt: the EDA boards dropped the jumper part, the
    # KiCad flow models it as fitted; bridge OSC_OUT -> CLK accordingly
    osc_net = next((k for k in used_idents if k.endswith("OSC_OUT")), None)
    clk_net = "G::CLK"
    jumper = []
    if osc_net and clk_net in nets:
        use(clk_net)
        jumper = [f"  assign {expr(clk_net)} = {expr(osc_net)};   // JP10001 fitted 1-2 shunt (internal osc)"]
    body += ["  // ---- JP10001 osc shunt ----"] + jumper + [""]
    body += ["  // ---- instances ----"] + inst_lines + [""]

    # wires: every used net minus ports/rails
    wire_names = {}
    for k in sorted(used):
        if k in port_override or k in ("G::+5V", "G::+3V3", "G::GND"):
            continue
        wire_names[k] = used_idents[k]
    # ensure ECO source nets are present even if only referenced by ECO
    for ref, stage, s_net, pa, pb in eco_wires:
        for k, i in used_idents.items():
            if i == s_net and k not in wire_names and k not in port_override:
                wire_names[k] = i

    wlines = []
    for k, name in sorted(wire_names.items(), key=lambda x: x[1]):
        wlines.append(f"  wire {name};")
    body = ["  // ---- nets ----"] + wlines + [""] + body

    text = "\n".join(header + body + ["endmodule", ""]) + "\n"
    # textual ECO rename: inside the target adder instance line, .p9(<old>) -> .p9(<c4>)
    out_lines = []
    eco_todo = {ref: (s_net, s_net + "_C4_eco") for ref, stage, s_net, pa, pb in eco_wires}
    for ln in text.split("\n"):
        done = set()
        for ref, (s_net, c4) in eco_todo.items():
            safe_ref = re.sub(r"[^A-Za-z0-9_]", "_", ref)
            if ref in done or f" {safe_ref} (" not in ln or f".p9({s_net})" not in ln:
                continue
            ln = ln.replace(f".p9({s_net})", f".p9({c4})")
            done.add(ref)
        out_lines.append(ln)
    text = "\n".join(out_lines)
    for ref, (s_net, c4) in eco_todo.items():
        if f".p9({c4})" not in text:
            print(f"  !! ECO rename for {ref} not applied")

    with open(os.path.join(OUTDIR, "cnn74_top_eda.v"), "w", encoding="utf-8",
              newline="\n") as f:
        f.write(text)
    with open(os.path.join(OUTDIR, "instance_map_eda.csv"), "w", newline="",
              encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ref", "model", "parttype", "board"])
        w.writerows(map_rows)

    print(f"instances: {len(inst_lines)}  pulls/series: {len(pull_lines)}  "
          f"nets: {len(wire_names)}  skipped: {skip_counts}")
    print(f"wrote {os.path.join(OUTDIR, 'cnn74_top_eda.v')}")


eco_renames = []


def expr_from_ident(base):
    return base


if __name__ == "__main__":
    main()
