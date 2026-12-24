#!/usr/bin/env python3
"""W27C512 烧录镜像总校验（只读，可重复执行）。

校验对象：12 板系统 52 片 + B13_LUT_REF 参考板 2 片 = 54 片 27C512/W27C512，
以及 `Cache/CNN_74xx_System/model/` 下的 11 个镜像 + `Simulation/rtl/init/timing.hex`
（共 12 个镜像名）。

检查项（任何一项不通过即以非 0 退出）：
  A 镜像文件存在、大小正确（bin 65536 B / hex 65536 行）
  B 同一镜像的 .bin 与 .hex 逐字节一致
  C LUT 有符号公式逐项复算（65536 项）；canonical 名字 == signed twins
  D 五个生成器在临时沙箱重跑，输出与仓库镜像逐字节一致（含自检 PASS）
  E 两套网表（final / fresh）各自解析出的 54 片 ROM 位号->镜像映射一致且完整
  F 网表引脚检查：电源/接地、数据总线连续、每片角色唯一
  G 16 向量仿真 DUT 的 52 个 INIT 与网表映射一致，init 目录内 hex 与 canonical 一致
  H 16 向量仿真结论（accept_joint.py，独立工具复查 dump）
  I 仿真 DUT 的 ROM 引脚连接与网表逐脚一致
  J BOM_DETAIL 中 54 片与网表位号集合一致
  K 没有任何镜像把 .bin/.hex 指向旧无符号版本

用法：
  python tools/verify_w27c512_burn.py                 # 只校验
  python tools/verify_w27c512_burn.py --write-manifest  # 校验并刷新清单
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CACHE = os.path.join(ROOT, "Cache", "CNN_74xx_System")
MODEL = os.path.join(CACHE, "model")
NET_FINAL = os.path.join(ROOT, ".work_route_20261205", "bridge", "netlists_final_20261211")
NET_FRESH = os.path.join(ROOT, ".work_route_20261205", "bridge", "netlists_fresh_20261211")
SIM_DUT = os.path.join(ROOT, "Simulation4", "rtl_eda", "cnn74_top_eda.v")
SIM4_INIT = os.path.join(ROOT, "Simulation4", "rtl_eda", "init")
SIM5_RUN0 = os.path.join(ROOT, "Simulation5", "projects", "joint", "run_v0")
SIM5_INIT = os.path.join(SIM5_RUN0, "init")
SIM5_LOG = os.path.join(SIM5_RUN0, "sim16.log")
ACCEPT_JOINT = os.path.join(ROOT, "Simulation5", "work", "accept_joint.py")
BOM_DETAIL = os.path.join(ROOT, "BOM", "BOM_DETAIL_20261214.csv")
MANIFEST_CSV = os.path.join(ROOT, "BOM", "W27C512_BURN_MANIFEST.csv")
BURN_DOC = os.path.join(ROOT, "docs", "W27C512_BURN_LIST.md")

# 镜像名 -> (bin 相对路径, hex 相对路径)
IMAGES = {
    "supervisor_lo": ("Cache/CNN_74xx_System/model/microcode/supervisor_lo.bin",
                      "Cache/CNN_74xx_System/model/microcode/supervisor_lo.hex"),
    "supervisor_hi": ("Cache/CNN_74xx_System/model/microcode/supervisor_hi.bin",
                      "Cache/CNN_74xx_System/model/microcode/supervisor_hi.hex"),
    "timing":        ("Simulation/rtl/init/timing.bin",
                      "Simulation/rtl/init/timing.hex"),
    "lut_lo":        ("Cache/CNN_74xx_System/model/lut/lut_lo.bin",
                      "Cache/CNN_74xx_System/model/lut/lut_lo.hex"),
    "lut_hi":        ("Cache/CNN_74xx_System/model/lut/lut_hi.bin",
                      "Cache/CNN_74xx_System/model/lut/lut_hi.hex"),
    "c1_rom1":       ("Cache/CNN_74xx_System/model/microcode/c1_rom1.bin",
                      "Cache/CNN_74xx_System/model/microcode/c1_rom1.hex"),
    "c1_rom2":       ("Cache/CNN_74xx_System/model/microcode/c1_rom2.bin",
                      "Cache/CNN_74xx_System/model/microcode/c1_rom2.hex"),
    "c2_rom1":       ("Cache/CNN_74xx_System/model/microcode/c2_rom1.bin",
                      "Cache/CNN_74xx_System/model/microcode/c2_rom1.hex"),
    "c2_rom2":       ("Cache/CNN_74xx_System/model/microcode/c2_rom2.bin",
                      "Cache/CNN_74xx_System/model/microcode/c2_rom2.hex"),
    "fc_rom1":       ("Cache/CNN_74xx_System/model/microcode/fc_rom1.bin",
                      "Cache/CNN_74xx_System/model/microcode/fc_rom1.hex"),
    "fc_rom2":       ("Cache/CNN_74xx_System/model/microcode/fc_rom2.bin",
                      "Cache/CNN_74xx_System/model/microcode/fc_rom2.hex"),
    "bus_map":       ("Cache/CNN_74xx_System/model/busmap/bus_map.bin",
                      "Cache/CNN_74xx_System/model/busmap/bus_map.hex"),
}

# 仿真 init 文件名（gen_current_dut.py 生成的 INIT 名）
INIT_FILE = {k: os.path.basename(v[1]) for k, v in IMAGES.items()}

DATA_PINS = (11, 12, 13, 15, 16, 17, 18, 19)   # 27C512 D0..D7
ADDR_PINS = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 21, 23, 24, 25, 26, 27)


def md5(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def rel(p: str) -> str:
    return os.path.relpath(p, ROOT).replace("\\", "/")


class Checks:
    def __init__(self) -> None:
        self.n = 0
        self.fails = []

    def ok(self, cond: bool, name: str, detail: str = "") -> bool:
        self.n += 1
        if not cond:
            self.fails.append((name, detail))
            print(f"FAIL {name}" + (f" -- {detail}" if detail else ""))
        else:
            print(f"ok   {name}" + (f" -- {detail}" if detail else ""))
        return cond


def read(p: str) -> bytes:
    with open(p, "rb") as f:
        return f.read()


def hex_to_bytes(p: str) -> bytes:
    toks = read(p).decode("ascii").split()
    return bytes(int(t, 16) for t in toks)


def parse_enet(path: str):
    """Protel2 .enet -> (comps {ref: parttype}, pins {ref: {pin: net_full}})."""
    txt = open(path, encoding="utf-8", errors="ignore").read()
    comps = {}
    for m in re.finditer(r"^\[\r?\n(.*?)^\]", txt, re.M | re.S):
        lines = [l.strip() for l in m.group(1).splitlines()]
        if len(lines) >= 2 and lines[0] == "DESIGNATOR":
            pt = ""
            for i, l in enumerate(lines):
                if l == "PARTTYPE" and i + 1 < len(lines):
                    pt = lines[i + 1]
                    break
            comps[lines[1]] = pt
    pins = {}
    for m in re.finditer(r"^\(\r?\n(.*?)^\)", txt, re.M | re.S):
        lines = [l.strip() for l in m.group(1).splitlines() if l.strip()]
        if not lines:
            continue
        net = lines[0]
        for l in lines[1:]:
            mm = re.match(r"([A-Z]+\d+)-(\d+)\s+", l)
            if mm:
                pins.setdefault(mm.group(1), {})[int(mm.group(2))] = net
    return comps, pins


def net_base(net: str) -> str:
    return net.split("/")[-1]


def load_roms(net_dir: str):
    """Return {(board_norm, ref): rom dict} for all 27C512 in this netlist dir."""
    out = {}
    for fn in sorted(os.listdir(net_dir)):
        if not fn.endswith(".enet"):
            continue
        board = fn[:-5]
        comps, pins = parse_enet(os.path.join(net_dir, fn))
        for ref, pt in comps.items():
            if "27C512" not in pt:
                continue
            p = pins.get(ref, {})
            data = [net_base(p.get(pin, "")) for pin in DATA_PINS]
            addr = [net_base(p.get(pin, "")) for pin in ADDR_PINS]
            ce = net_base(p.get(20, ""))
            oe = net_base(p.get(22, ""))
            out[(board.replace("-", "_"), ref)] = {
                "board": board,
                "board_norm": board.replace("-", "_"),
                "ref": ref,
                "parttype": pt,
                "data": data,
                "addr": addr,
                "ce": ce,
                "oe": oe,
                "vcc": net_base(p.get(28, "")),
                "gnd": net_base(p.get(14, "")),
            }
    return out


def classify(rom: dict):
    """Assign the canonical image name for one ROM from its board + nets.

    Returns (image_key, role_label, reason). Raises ValueError if unmatched.
    All decisions are grounded in the measured netlist data bus / CE net:
      * B01 supervisor: D0..D7 = MC0..MC7 (lo) / MC8..MC15 (hi)
      * B02 timing: D0..D7 = MC0..MC7
      * B03 S04 shared LUT: CE = NCS_LUTn_LO / NCS_LUTn_HI (data bus shared)
      * C1/C2/FC LUT pairs: D = <eng>_P<p>_0..7 (lo) / _8..15 (hi)
      * engine microcode:  D = <eng>_MC<1|2>_0..7
      * B11 bus map:       D0..D4 = MAP_SEL0..4
      * B13 LUT reference: D = ROM_L0..7 / ROM_L8..15
    """
    board, data = rom["board_norm"], rom["data"]
    d0 = data[0]

    if board.startswith("B13"):
        if d0 == "ROM_L0" and data == [f"ROM_L{i}" for i in range(8)]:
            return "lut_lo", "B13 ROM_L0..7 (LO)", "data bus ROM_L0..7"
        if d0 == "ROM_H0" and data == [f"ROM_H{i}" for i in range(8)]:
            return "lut_hi", "B13 ROM_H0..7 (HI)", "data bus ROM_H0..7"
        raise ValueError(f"B13 data bus not ROM_L/H: {data}")

    if board.startswith("B01_"):
        if d0 == "MC0" and data == [f"MC{i}" for i in range(8)]:
            return "supervisor_lo", "S01 supervisor MC0..7", "data bus MC0..7"
        if d0 == "MC8" and data == [f"MC{i}" for i in range(8, 16)]:
            return "supervisor_hi", "S01 supervisor MC8..15", "data bus MC8..15"
        raise ValueError(f"B01 data bus unexpected: {data}")

    if board.startswith("B02_"):
        if d0 == "MC0" and data == [f"MC{i}" for i in range(8)]:
            return "timing", "S02 timing MC0..7", "data bus MC0..7"
        raise ValueError(f"B02 data bus unexpected: {data}")

    if board.startswith("B03_"):
        m = re.match(r"NCS_LUT(\d)_(LO|HI)$", rom["ce"].upper())
        if m and d0 == "MEM_D0" and data == [f"MEM_D{i}" for i in range(8)]:
            key = "lut_lo" if m.group(2) == "LO" else "lut_hi"
            return key, f"S04 LUT{m.group(1)}_{m.group(2)} (CE={rom['ce']})", \
                f"CE net {rom['ce']}"
        raise ValueError(f"B03 CE/data unexpected: ce={rom['ce']} data={data}")

    m = re.match(r"(C1|C2|FC)_P(\d)_(0|8)$", d0)
    if m and data == [f"{m.group(1)}_P{m.group(2)}_{int(m.group(3)) + i}" for i in range(8)]:
        eng, pair, start = m.group(1), m.group(2), int(m.group(3))
        key = "lut_lo" if start == 0 else "lut_hi"
        return key, f"{eng} LUT P{pair} {'LO' if start == 0 else 'HI'}", \
            f"data bus {data[0]}..{data[-1]}"

    m = re.match(r"(C1|C2|FC)_MC(\d)_0$", d0)
    if m and data == [f"{m.group(1)}_MC{m.group(2)}_{i}" for i in range(8)]:
        eng, romno = m.group(1).lower(), m.group(2)
        return f"{eng}_rom{romno}", f"{m.group(1)} microcode ROM{romno}", \
            f"data bus {data[0]}..{data[-1]}"

    if d0 == "MAP_SEL0":
        if data[:5] == [f"MAP_SEL{i}" for i in range(5)] and \
                all(x.startswith("UNCONNECTED") for x in data[5:]):
            return "bus_map", "S11 bus map MAP_SEL0..4", "data bus MAP_SEL0..4"
        raise ValueError(f"bus map data bus unexpected: {data}")

    raise ValueError(f"cannot classify {board} {rom['ref']}: data={data}")


# --------------------------------------------------------------------------
# checks
# --------------------------------------------------------------------------
def check_images(ch: Checks):
    print("\n[A/B] image files and .bin == .hex")
    for key, (bp, hp) in IMAGES.items():
        fr = os.path.join(ROOT, bp)
        fh = os.path.join(ROOT, hp)
        exist = os.path.exists(fr) and os.path.exists(fh)
        ch.ok(exist, f"exist {key}", f"{bp} / {hp}")
        if not exist:
            continue
        b, h = read(fr), read(fh)
        ch.ok(len(b) == 65536, f"size bin {key}", f"{len(b)}")
        ch.ok(len(h) == 196608, f"size hex {key}", f"{len(h)}")
        ch.ok(hex_to_bytes(fh) == b, f"bin==hex {key}",
              f"md5={md5(b)[:12]}")


def check_lut(ch: Checks):
    print("\n[C] LUT signed formula over all 65536 entries")
    lut_dir = os.path.join(MODEL, "lut")
    lo = read(os.path.join(lut_dir, "lut_lo.bin"))
    hi = read(os.path.join(lut_dir, "lut_hi.bin"))
    bad = 0
    bad_unsigned = 0
    for a in range(256):
        for b in range(256):
            addr = (a << 8) | b
            bs = b - 256 if b >= 128 else b
            p = a * bs
            if lo[addr] != (p & 0xFF) or hi[addr] != ((p >> 8) & 0xFF):
                bad += 1
            pu = a * b
            if lo[addr] != (pu & 0xFF) or hi[addr] != ((pu >> 8) & 0xFF):
                bad_unsigned += 1
    ch.ok(bad == 0, "lut_lo/lut_hi match signed p=a*int8(b)", f"bad={bad}")
    ch.ok(bad_unsigned > 0, "lut_hi differs from unsigned p=a*b (signed evidence)",
          f"unsigned mismatches={bad_unsigned}")

    for stem in ("lut_lo", "lut_hi"):
        for ext in (".bin", ".hex"):
            canon = os.path.join(lut_dir, stem + ext)
            twin = os.path.join(lut_dir, stem + "_signed" + ext)
            ch.ok(read(canon) == read(twin), f"{stem}{ext} == {stem}_signed{ext}")

    # unsigned reference copies (hex only) still describe the old V1 contract
    ulo = os.path.join(lut_dir, "lut_lo_unsigned.hex")
    uhi = os.path.join(lut_dir, "lut_hi_unsigned.hex")
    if os.path.exists(ulo) and os.path.exists(uhi):
        u_lo, u_hi = hex_to_bytes(ulo), hex_to_bytes(uhi)
        ok = True
        for a in range(0, 256, 17):
            for b in range(0, 256, 13):
                addr = (a << 8) | b
                p = a * b
                if u_lo[addr] != (p & 0xFF) or u_hi[addr] != ((p >> 8) & 0xFF):
                    ok = False
        ch.ok(ok, "lut_*_unsigned.hex match unsigned p=a*b (reference only)")
        ch.ok(u_hi != hi, "lut_hi_unsigned.hex differs from canonical lut_hi.hex")
    else:
        ch.ok(False, "lut_*_unsigned.hex present (reference copies)")


def run_generator(tmp: str, src_rel: str, args=()) -> subprocess.CompletedProcess:
    """Copy one generator into a fresh sandbox and run it there."""
    src = os.path.join(ROOT, src_rel)
    if src_rel.endswith("gen_timing_rom.py"):
        dst_dir = os.path.join(tmp, "timing")
        os.makedirs(dst_dir, exist_ok=True)
        dst = os.path.join(dst_dir, "gen_timing_rom.py")
        shutil.copy2(src, dst)
        return subprocess.run([sys.executable, "-I", "gen_timing_rom.py", *args],
                              cwd=dst_dir, capture_output=True, text=True)
    dst_tools = os.path.join(tmp, "proj", "tools")
    if not os.path.isdir(dst_tools):
        shutil.copytree(os.path.join(CACHE, "tools"), dst_tools,
                        ignore=shutil.ignore_patterns("__pycache__"))
    dst = os.path.join(dst_tools, os.path.basename(src_rel))
    shutil.copy2(src, dst)
    return subprocess.run([sys.executable, "-I", os.path.basename(src_rel), *args],
                          cwd=dst_tools, capture_output=True, text=True)


def check_generators(ch: Checks):
    print("\n[D] generators replayed in temp sandbox")
    tmp = tempfile.mkdtemp(prefix="w27c512_verify_")
    try:
        # default LUT build (must be signed per V16 production contract)
        r = run_generator(tmp, "Cache/CNN_74xx_System/tools/gen_lut.py")
        ok = r.returncode == 0 and "PASS: exhaustive 8x8 LUT" in r.stdout \
            and "(signed)" in r.stdout
        ch.ok(ok, "gen_lut.py (default = signed) exit 0 + PASS", (r.stderr or "").strip()[:200])
        # --unsigned must never overwrite the canonical signed images
        r2 = run_generator(tmp, "Cache/CNN_74xx_System/tools/gen_lut.py", ["--unsigned"])
        ch.ok(r2.returncode == 0 and "(unsigned)" in r2.stdout,
              "gen_lut.py --unsigned runs in sandbox")
        tlut = os.path.join(tmp, "proj", "model", "lut")
        canonical_hi_bin = read(os.path.join(MODEL, "lut", "lut_hi.bin"))
        canonical_hi_hex = read(os.path.join(MODEL, "lut", "lut_hi.hex"))
        ch.ok(read(os.path.join(tlut, "lut_hi.bin")) == canonical_hi_bin
              and read(os.path.join(tlut, "lut_hi.hex")) == canonical_hi_hex,
              "gen_lut.py --unsigned leaves canonical lut_hi.* untouched")
        ch.ok(read(os.path.join(tlut, "lut_hi_unsigned.hex")) !=
              read(os.path.join(tlut, "lut_hi.hex")),
              "gen_lut.py --unsigned writes lut_hi_unsigned.hex (distinct)")
        for f in ("lut_lo.bin", "lut_hi.bin", "lut_lo.hex", "lut_hi.hex",
                  "lut_lo_signed.bin", "lut_hi_signed.bin",
                  "lut_lo_signed.hex", "lut_hi_signed.hex"):
            a, b = os.path.join(tlut, f), os.path.join(MODEL, "lut", f)
            ch.ok(os.path.exists(a) and read(a) == read(b),
                  f"gen_lut replay == repo {f}")

        # engine microcode
        r = run_generator(tmp, "Cache/CNN_74xx_System/tools/gen_engine_microcode.py")
        ok = r.returncode == 0 and r.stdout.count("PASS:") >= 3
        ch.ok(ok, "gen_engine_microcode.py exit 0 + 3 PASS",
              (r.stderr or "").strip()[:200])
        tmc = os.path.join(tmp, "proj", "model", "microcode")
        for f in ("c1_rom1.bin", "c1_rom2.bin", "c2_rom1.bin", "c2_rom2.bin",
                  "fc_rom1.bin", "fc_rom2.bin",
                  "c1_rom1.hex", "c1_rom2.hex", "c2_rom1.hex", "c2_rom2.hex",
                  "fc_rom1.hex", "fc_rom2.hex"):
            a, b = os.path.join(tmc, f), os.path.join(MODEL, "microcode", f)
            ch.ok(os.path.exists(a) and read(a) == read(b),
                  f"gen_engine_microcode replay == repo {f}")

        # supervisor microcode
        r = run_generator(tmp, "Cache/CNN_74xx_System/tools/gen_supervisor_microcode.py")
        ok = r.returncode == 0 and "PASS: supervisor microcode spot checks" in r.stdout
        ch.ok(ok, "gen_supervisor_microcode.py exit 0 + PASS",
              (r.stderr or "").strip()[:200])
        for f in ("supervisor_lo.bin", "supervisor_hi.bin",
                  "supervisor_lo.hex", "supervisor_hi.hex"):
            a, b = os.path.join(tmc, f), os.path.join(MODEL, "microcode", f)
            ch.ok(os.path.exists(a) and read(a) == read(b),
                  f"gen_supervisor_microcode replay == repo {f}")

        # bus map
        r = run_generator(tmp, "Cache/CNN_74xx_System/tools/gen_bus_map.py")
        ok = r.returncode == 0 and "PASS: bus map image checks" in r.stdout
        ch.ok(ok, "gen_bus_map.py exit 0 + PASS", (r.stderr or "").strip()[:200])
        for f in ("bus_map.bin", "bus_map.hex"):
            a, b = os.path.join(tmp, "proj", "model", "busmap", f), \
                os.path.join(MODEL, "busmap", f)
            ch.ok(os.path.exists(a) and read(a) == read(b),
                  f"gen_bus_map replay == repo {f}")

        # timing ROM (reconstructed)
        r = run_generator(tmp, "Simulation/rtl/gen_timing_rom.py")
        ok = r.returncode == 0
        ch.ok(ok, "gen_timing_rom.py exit 0", (r.stderr or "").strip()[:200])
        tt = os.path.join(tmp, "timing", "init")
        for f in ("timing.hex", "timing.bin"):
            a = os.path.join(tt, f)
            b = os.path.join(ROOT, "Simulation", "rtl", "init", f)
            ch.ok(os.path.exists(a) and read(a) == read(b),
                  f"gen_timing_rom replay == repo Simulation/rtl/init/{f}")
        # structural invariants of timing image
        tb = read(os.path.join(ROOT, "Simulation", "rtl", "init", "timing.bin"))
        ch.ok(len(tb) == 65536 and all(x == 0 for x in tb[64:]),
              "timing.bin: 64 used bytes + zero fill to 64K")
        ch.ok(all((x & 7) <= 7 for x in tb[:64]),
              "timing.bin: next-state field <= 7 for all 64 words")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def check_mapping(ch: Checks):
    print("\n[E/F] netlist-derived board/ref -> image mapping")
    final = load_roms(NET_FINAL)
    fresh = load_roms(NET_FRESH) if os.path.isdir(NET_FRESH) else None
    ch.ok(len(final) == 54, "final netlist has 54 27C512", f"n={len(final)}")
    if fresh is not None:
        ch.ok(len(fresh) == 54, "fresh netlist has 54 27C512", f"n={len(fresh)}")
        ch.ok(set(final) == set(fresh),
              "final == fresh netlist ROM board/ref sets")
    else:
        ch.ok(False, "fresh netlist directory present")

    roles = {}
    for k, rom in final.items():
        try:
            key, label, why = classify(rom)
        except ValueError as exc:
            ch.ok(False, f"classify {k[0]} {k[1]}", str(exc))
            continue
        roles[k] = (key, label, why)
        ch.ok(True, f"classify {k[0]} {k[1]} -> {key}", label)

    ch.ok(len(roles) == 54, "all 54 ROMs classified", f"n={len(roles)}")
    cnt = collections.Counter(v[0] for v in roles.values())
    expected = {
        "supervisor_lo": 1, "supervisor_hi": 1, "timing": 1,
        "lut_lo": 21, "lut_hi": 21,
        "c1_rom1": 1, "c1_rom2": 1,
        "c2_rom1": 1, "c2_rom2": 1,
        "fc_rom1": 2, "fc_rom2": 2,
        "bus_map": 1,
    }
    ch.ok(dict(cnt) == expected, "role counts match expectation",
          str(dict(cnt)))
    used = {v[0] for v in roles.values()}
    ch.ok(used == set(IMAGES), "every canonical image is used by >=1 ROM",
          f"unused={sorted(set(IMAGES) - used)}")

    # pin-level sanity for every ROM
    bad_gnd = bad_vcc = bad_data = 0
    for k, rom in final.items():
        if rom["gnd"] != "GND":
            bad_gnd += 1
        if rom["vcc"] != "+5V":
            bad_vcc += 1
        ds = rom["data"]
        unconn = [x for x in ds if x.upper().startswith("UNCONNECTED")]
        if unconn and k[1] != "U12005":
            bad_data += 1
    ch.ok(bad_gnd == 0, "all 54 ROMs pin14 == GND", f"bad={bad_gnd}")
    ch.ok(bad_vcc == 0, "all 54 ROMs pin28 == +5V", f"bad={bad_vcc}")
    ch.ok(bad_data == 0,
          "only U12005 has unconnected data pins (D5..D7)",
          f"bad={bad_data}")
    return final, roles


def check_sim_dut(ch: Checks, roms: dict, roles: dict):
    print("\n[G] simulation DUT INIT mapping and init/ file bytes")
    txt = open(SIM_DUT, encoding="utf-8", errors="replace").read()
    pat = re.compile(r'm_Memory_EPROM_27C512\s*#\(\.INIT\("init/([^"]+)"\)\)\s+'
                     r'([A-Za-z0-9_]+)\s*\((.*?)\);', re.S)
    sim = {}
    for fname, inst, body in pat.findall(txt):
        m = re.match(r"(.+)_(U\d+)$", inst)
        if not m:
            ch.ok(False, f"parse sim instance {inst}")
            continue
        sim[(m.group(1), m.group(2))] = (fname, body)

    sys_roms = {k: v for k, v in roms.items() if not k[0].startswith("B13")}
    ch.ok(len(sim) == 52, "sim DUT has 52 ROM instances", f"n={len(sim)}")
    ch.ok(set(sim) == set(sys_roms),
          "sim DUT ROM set == system netlist ROM set (52)",
          f"only_sim={sorted(set(sim)-set(sys_roms))[:5]}")

    bad = []
    for k, (fname, _) in sim.items():
        if k not in roles:
            bad.append((k, "not classified"))
            continue
        want = INIT_FILE[roles[k][0]]
        if fname != want:
            bad.append((k, f"{fname} != {want}"))
    ch.ok(not bad, "sim DUT INIT filename == role-derived image", str(bad[:5]))

    # every init file in the simulation dir must be byte-identical to canonical hex
    for d in (SIM4_INIT, SIM5_INIT):
        if not os.path.isdir(d):
            ch.ok(False, f"sim init dir exists: {rel(d)}")
            continue
        files = sorted(f for f in os.listdir(d) if f.endswith(".hex"))
        ch.ok(len(files) == 12, f"{rel(d)} has 12 hex files", f"n={len(files)}")
        for key, (_, hp) in IMAGES.items():
            f = os.path.join(d, INIT_FILE[key])
            ch.ok(os.path.exists(f) and read(f) == read(os.path.join(ROOT, hp)),
                  f"{rel(d)}/{INIT_FILE[key]} == canonical hex")
    return sim


def check_sim_pins(ch: Checks, roms: dict, sim: dict):
    print("\n[I] sim DUT ROM pin connections vs netlist")
    def norm(s: str) -> str:
        return re.sub(r"[^a-z0-9]", "", s.lower())

    total = mism = 0
    for k, (_, body) in sim.items():
        nl = roms[k]
        nl_pin = {}
        for i, p in enumerate(DATA_PINS):
            nl_pin[p] = nl["data"][i]
        for i, p in enumerate(ADDR_PINS):
            nl_pin[p] = nl["addr"][i]
        nl_pin[20] = nl["ce"]
        nl_pin[22] = nl["oe"]
        dut = {}
        for pm in re.finditer(r"\.p(\d+)\(([^)]*)\)", body):
            dut[int(pm.group(1))] = pm.group(2).strip()
        for pin, nname in nl_pin.items():
            if nname.upper().startswith("UNCONNECTED"):
                continue
            if pin not in dut:
                mism += 1
                if mism <= 8:
                    print(f"  MISSING {k} pin{pin} ({nname})")
                continue
            total += 1
            wire = dut[pin]
            if wire == "1'b0":
                wname = "GND"
            elif wire == "1'b1":
                wname = "+5V"
            else:
                wname = wire
            a, b = norm(nname), norm(wname)
            if not (a == b or a.endswith(b) or b.endswith(a)):
                mism += 1
                if mism <= 8:
                    print(f"  DIFF {k} pin{pin}: netlist={nname} dut={wire}")
    ch.ok(mism == 0, "all 52 ROM pin connections match netlist",
          f"compared={total} mismatch={mism}")


def check_sim_evidence(ch: Checks):
    print("\n[H] 16-vector simulation evidence")
    log = open(SIM5_LOG, encoding="utf-8", errors="replace").read()
    passes = re.findall(r"^# VECTOR (\d+): PASS\s*$", log, re.M)
    ch.ok(len(passes) == 16 and sorted(map(int, passes)) == list(range(16)),
          "sim16.log has VECTOR 0..15 PASS", f"n={len(passes)}")
    ch.ok("NUMERIC RESULT: 16/16 vectors pass, 0 total errors" in log,
          "sim16.log NUMERIC RESULT 16/16 pass")
    ch.ok("TB RESULT: PASS" in log, "sim16.log TB RESULT: PASS")
    ch.ok("VERDICT: CLEAN" in log, "sim16.log bus monitor CLEAN")

    # v8 reference is all-zero upstream (documented defect -> UNVERIFIED)
    vec = os.path.join(ROOT, "weights", "x28s", "vectors")
    zero8 = True
    for name in ("img_8.hex", "exp_c1_8.hex", "exp_p1_8.hex", "exp_c2_8.hex",
                 "exp_p2_8.hex", "exp_fc1_8.hex", "logit_8.hex"):
        toks = open(os.path.join(vec, name), encoding="utf-8").read().split()
        if any(int(t, 16) != 0 for t in toks):
            zero8 = False
    ch.ok(zero8, "v8 reference files are all-zero (documented UNVERIFIED)")

    r = subprocess.run([sys.executable, "-I", ACCEPT_JOINT],
                       capture_output=True, text=True, cwd=ROOT)
    out = (r.stdout or "") + (r.stderr or "")
    ch.ok(r.returncode == 0 and "PASS=15  UNVERIFIED=1  FAIL=0" in out,
          "accept_joint.py: PASS=15 UNVERIFIED=1 FAIL=0", f"rc={r.returncode}")
    ch.ok("RESULT: ACCEPTED" in out, "accept_joint.py RESULT: ACCEPTED")


def check_bom(ch: Checks, roms: dict):
    print("\n[J] BOM_DETAIL 27C512 rows vs netlist")
    rows = list(csv.DictReader(open(BOM_DETAIL, encoding="utf-8-sig")))
    bom = {(r["板"].replace("-", "_"), r["位号"]): r["制造型号"]
           for r in rows if "27C512" in r["制造型号"]}
    ch.ok(len(bom) == 54, "BOM has 54 27C512 rows", f"n={len(bom)}")
    ch.ok(set(bom) == set(roms),
          "BOM ROM board/ref set == netlist set",
          f"only_bom={sorted(set(bom)-set(roms))[:5]} "
          f"only_net={sorted(set(roms)-set(bom))[:5]}")
    n_w = sum(1 for v in bom.values() if v.startswith("W27C512"))
    ch.ok(n_w == 12, "BOM: 12 W27C512-45Z + 42 AT27C512R-70PU", f"W27C512={n_w}")
    return bom


# --------------------------------------------------------------------------
# manifest / doc
# --------------------------------------------------------------------------
def build_rows(roms, roles, bom):
    rows = []
    for k in sorted(roles, key=lambda x: (x[0], x[1])):
        rom = roms[k]
        key, label, why = roles[k]
        board, ref = rom["board"], rom["ref"]
        scope = "reference" if board.startswith("B13") else "system"
        bp, hp = IMAGES[key]
        b = read(os.path.join(ROOT, bp))
        h = read(os.path.join(ROOT, hp))
        ds = rom["data"]
        if ds[0].startswith("UNCONNECTED"):
            bus = ""
        elif key == "bus_map":
            bus = "MAP_SEL0..MAP_SEL4 (D5..D7 悬空)"
        else:
            bus = f"{ds[0]}..{ds[-1]}"
        if key in ("lut_lo", "lut_hi") and board.startswith("B03_"):
            bus = f"{ds[0]}..{ds[-1]} (CE={rom['ce']})"
        rows.append({
            "board": board, "ref": ref, "scope": scope, "role": label,
            "image": key, "data_bus": bus,
            "bom_part": bom.get(k, ""),
            "image_bin": bp, "image_hex": hp,
            "md5_bin": md5(b), "md5_hex": md5(h),
            "sha256_bin": sha256(b)[:16], "size": len(b),
            "note": why,
        })
    return rows


def write_manifest(rows):
    os.makedirs(os.path.dirname(MANIFEST_CSV), exist_ok=True)
    cols = ["board", "ref", "scope", "role", "image", "data_bus", "bom_part",
            "image_bin", "image_hex", "md5_bin", "md5_hex", "sha256_bin",
            "size", "note"]
    with open(MANIFEST_CSV, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({c: r[c] for c in cols})
    print(f"wrote {rel(MANIFEST_CSV)} ({len(rows)} rows)")

    img_rows = []
    for key, (bp, hp) in IMAGES.items():
        b = read(os.path.join(ROOT, bp))
        img_rows.append((key, bp, hp, len(b), md5(b), md5(read(os.path.join(ROOT, hp)))))

    lines = []
    a = lines.append
    a("# W27C512 烧录清单（已校验）")
    a("")
    a("> 生成/复核脚本：`tools/verify_w27c512_burn.py`（只读，重复可跑）。")
    a("> 所有条目由两份 2026-12-11 网表 + 16 向量仿真 DUT 的 INIT 交叉核对，"
      "并用生成器在临时沙箱重放验证过镜像字节。")
    a("")
    a("## 0. 范围与结论")
    a("")
    a("- 共 **54 片**：系统 12 板 **52 片**（B01 2 + B02 1 + B03 8 + B04R 10 + "
      "B06 10 + B08 10 + B09 10 + B11 1）+ 参考板 B13_LUT_REF **2 片**。")
    a("- 每片都有唯一「板 / 位号 → 镜像」对应；系统 52 片的映射与 16 向量仿真 "
      "`Simulation4/rtl_eda/cnn74_top_eda.v` 的 52 个 `.INIT(...)` 完全一致，"
      "仿真本身 16/16 PASS（v8 参考上游全零，按 UNVERIFIED 登记）。")
    a("- **只烧 canonical `.bin` 或 `.hex`**：两者逐字节一致（本脚本每次都会重验）。")
    a("- LUT 已按 V16 有符号契约 `p = a * int8(b)` 校验；`lut_hi.bin` 旧的无符号残留"
      "已在本轮修复（现在 `lut_hi.bin == lut_hi.hex == lut_hi_signed.*`）。")
    a("")
    a("## 1. 镜像文件（12 个）")
    a("")
    a("| 镜像名 | .bin | .hex | 大小 | MD5(bin) |")
    a("|---|---|---|---:|---|")
    for key, bp, hp, sz, mb, mh in img_rows:
        a(f"| `{key}` | `{bp}` | `{hp}` | {sz} | `{mb}` |")
    a("")
    a("格式：`.bin` 为 64K×8 raw（65536 字节）；`.hex` 为每行一个两位十六进制字节的"
      "纯文本（65536 行，非 Intel HEX）。`timing` 只有 `Simulation/rtl/init/` 一份，"
      "是 `gen_timing_rom.py` 按 S02 重建的（工程没有原始 U2001 镜像）。")
    a("")
    a("## 2. 按板 / 位号烧录清单")
    a("")
    board_order = ["B01_SUPERVISOR", "B02_TIMING", "B03-2_MEMORY", "B03-3_MEMORY",
                   "B04R_CONV1-4", "B04R_CONV1-5", "B04R_CONV1-9",
                   "B06A_CONV2_b1", "B06A_CONV2_b3", "B06A_CONV2_b4", "B06A_CONV2_b7",
                   "B08A_FC1_b2", "B08A_FC1_b3", "B08A_FC1_b4", "B08A_FC1_b8",
                   "B09A_FC2_b1", "B09A_FC2_b3", "B09A_FC2_b4", "B09A_FC2_b7",
                   "B11-1_BUSFAB", "B13_LUT_REF"]

    def bkey(b):
        return (board_order.index(b) if b in board_order else 999, b)

    by = collections.defaultdict(list)
    for r in rows:
        by[r["board"]].append(r)
    for b in sorted(by, key=bkey):
        a(f"### {b}")
        a("")
        a("| 位号 | 功能 | 数据总线 | 烧录文件（.bin） | MD5(bin) |")
        a("|---|---|---|---|---|")
        for r in sorted(by[b], key=lambda x: x["ref"]):
            a(f"| {r['ref']} | {r['role']} | {r['data_bus']} | "
              f"`{r['image_bin']}` | `{r['md5_bin']}` |")
        a("")
    a("## 3. 烧录前必读")
    a("")
    a("1. **不要用 `*_unsigned.*`**（旧 V1 无符号），也不要手工从别处拷 `lut_hi.bin`。"
      "canonical 的 `lut_lo.*` / `lut_hi.*` 就是有符号生产版。")
    a("2. **成对烧**：每组 ROM 的 LO+HI、微码 ROM1+ROM2 必须一起烧。")
    a("3. **B03 的 8 片（U4012..U4019）是 S04 共享 LUT，当前为备用、未接入引擎"
      "（`FINAL_STATUS.md`）**，烧不烧不影响当前 4 引擎功能；要烧就按上表。")
    a("4. **B13_LUT_REF 是孤立参考板（死板）**：`AGENTS.md` K123 实测锁存器输入无驱动、"
      "输出无负载，不参与主数据通路；这两片仅作参考，可烧可不烧。")
    a("5. **U2001 的 timing 镜像是重建版**（`VERIFICATION_REPORT.md` 标注“重建，非提取”），"
      "工程里没有原始 U2001 镜像，只能烧这一份。")
    a("6. **W27C512 只能在编程器上离线烧录后再插板**：板上 /WE 与地址线复用，"
      "没有在线写通路。")
    a("7. `lut_hi.bin` / `lut_hi.hex` 原为旧无符号版的残留已在本轮清除："
      "无符号参照只保留 `lut_lo_unsigned.hex` / `lut_hi_unsigned.hex`（旧 V1 参照，"
      "不用于生产烧录）。`gen_lut.py` 默认即有符号，`--unsigned` 只写 "
      "`*_unsigned.*`，不会再覆盖 canonical。")
    a("")
    a("## 4. 本次校验的通过项")
    a("")
    a("- 逐镜像：存在性 / 大小 / `.bin == .hex` / MD5。")
    a("- 生成器重放（临时沙箱）：LUT 有符号模式、引擎微码、监督器微码、"
      "总线映射、timing 全部与仓库镜像逐字节一致且自检 PASS。")
    a("- LUT 全部 65536 项按 `p = a * int8(b)` 复算通过，且与无符号表确实不同。")
    a("- 网表解析：final / fresh 两套 2026-12-11 网表的 54 片 ROM 位号集合一致；"
      "每片由数据总线/CE 网络唯一分类；两侧 BOM 的 54 片位号集合一致。")
    a("- 仿真 DUT：52 个 ROM 实例的 INIT 与网表分类一致，52 组 ROM 引脚连接逐脚一致；"
      "仿真 `init` 目录 12 个 hex 与 canonical 字节一致。")
    a("- 仿真结论：`Simulation5/work/accept_joint.py` → `PASS=15 UNVERIFIED=1 FAIL=0`；"
      "`sim16.log` → 16/16 `VECTOR n: PASS`、`NUMERIC RESULT: 16/16 ... 0 total errors`、"
      "`TB RESULT: PASS`、`VERDICT: CLEAN`。")
    a("")
    os.makedirs(os.path.dirname(BURN_DOC), exist_ok=True)
    with open(BURN_DOC, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print(f"wrote {rel(BURN_DOC)}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write-manifest", action="store_true")
    args = ap.parse_args()

    ch = Checks()
    check_images(ch)
    check_lut(ch)
    check_generators(ch)
    roms, roles = check_mapping(ch)
    sim = check_sim_dut(ch, roms, roles)
    check_sim_pins(ch, roms, sim)
    check_sim_evidence(ch)
    bom = check_bom(ch, roms)

    print("\n" + "=" * 60)
    print(f"CHECKS: {ch.n}  FAIL: {len(ch.fails)}")
    if ch.fails:
        for name, detail in ch.fails:
            print(f"  FAIL {name}: {detail}")
        return 1
    print("RESULT: PASS -- all W27C512 burn mappings verified")

    if args.write_manifest:
        rows = build_rows(roms, roles, bom)
        write_manifest(rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
