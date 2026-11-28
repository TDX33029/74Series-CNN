#!/usr/bin/env python3
"""把封装名解析成真实几何（离线，不依赖 EDA）。

为什么能从名字解析：
  EasyEDA 的封装名把关键尺寸都编码进去了：
    DIP-16_L19.8-W6.6-P2.54-LS7.6-BL
           └长度  └宽度 └脚距  └跨距(两排脚中心距)
  R0402 / SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR / LED-TH_L5.0-W2.0-RD
  HDR-TH_64P-P2.54-V-M-R2-C32-S2.54-2  (2 排 × 32 脚)

「本体」用于摆放（占地），「跨距 LS」用于算引脚实际位置。
  * DIP: 引脚在长边两侧，沿长度方向间距 P，两排中心相距 LS
  * 2 脚片式（0402/R0603…）: 焊盘在长轴两端
  * SOT-23-3: 3 脚，单侧 2 脚间距 P，另一侧 1 脚居中，跨距 LS
  * LED-TH 圆灯: 2 脚，间距 P（THT 贯穿六层）
  * HDR 2×N: 2 排 × N 脚，间距 P，两排相距 P

单位统一 mm。
"""
from __future__ import annotations

import re

# ---------------- 封装几何表 ----------------

class Fp:
    """一个封装的真实几何。"""

    __slots__ = ("name", "kind", "npins", "body_l", "body_w",
                 "pitch", "lead_span", "tht", "rows", "cols", "pins")

    def __init__(self, name, kind, npins, body_l, body_w, pitch,
                 lead_span, tht, rows=1, cols=1, pins=None):
        self.name = name
        self.kind = kind          # dip / chip2 / sot23 / led / hdr
        self.npins = npins
        self.body_l = body_l      # 沿 X
        self.body_w = body_w      # 沿 Y
        self.pitch = pitch
        self.lead_span = lead_span
        self.tht = tht            # True=通孔（贯穿所有层）
        self.rows = rows
        self.cols = cols
        self.pins = pins or []    # [(num, dx, dy)] 相对本体中心

    def pin_list(self):
        """[(number, dx, dy)] 相对本体中心。"""
        return self.pins

    def courtyard(self, margin=0.5):
        return (self.body_l + 2 * margin) * (self.body_w + 2 * margin)

    def __repr__(self):
        return "<Fp %s %s %dpin %.1fx%.1f>" % (
            self.name, self.kind, self.npins, self.body_l, self.body_w)


def _f(s, key, default=None):
    m = re.search(r"%s([0-9.]+)" % re.escape(key), s)
    return float(m.group(1)) if m else default


def _dip_pins(npins, pitch, span, body_l):
    """DIP 引脚：本体长边沿 X，两排引脚沿 Y 分居 ±span/2。

    编号惯例（DIP-16）：1..8 在 -span/2 一排（从 -X 端起），
    9..16 在 +span/2 一排（从 +X 端起反向）。
    """
    half = npins // 2
    out = []
    x0 = (half - 1) * pitch / 2.0
    for i in range(half):
        out.append((str(i + 1), x0 - i * pitch, -span / 2.0))
    for i in range(npins - half):
        out.append((str(half + i + 1), -x0 + i * pitch, span / 2.0))
    return out, body_l, max(span + 1.6, 6.0)


def parse(name, parttype=None):
    """封装名 -> Fp。识别不了就返回 None（调用方按保守默认处理）。"""
    n = name.strip()

    # ---- DIP / PDIP ----
    m = re.match(r"P?DIP-(\d+)_L([0-9.]+)-W([0-9.]+)-P([0-9.]+)-LS([0-9.]+)", n)
    if m:
        npins = int(m.group(1))
        L, W, P, LS = (float(m.group(2)), float(m.group(3)),
                       float(m.group(4)), float(m.group(5)))
        pins, bl, bw = _dip_pins(npins, P, LS, L)
        return Fp(n, "dip", npins, L, W, P, LS, True, pins=pins)

    # ---- 2 脚片式电阻/电容 0402/0603/0805 ----
    m = re.match(r"R(\d{4})$", n) or re.match(r"C(\d{4})$", n)
    if m:
        code = m.group(1)
        L = int(code[:2]) * 0.254      # 0402 -> 1.016mm
        W = int(code[2:]) * 0.254      # -> 0.508mm
        pitch = L * 0.85
        pins = [("1", -pitch / 2, 0.0), ("2", pitch / 2, 0.0)]
        return Fp(n, "chip2", 2, L, W, pitch, pitch, False, pins=pins)

    # ---- SOT-23-3 ----
    m = re.match(r"SOT-23-(\d+)_L([0-9.]+)-W([0-9.]+)-P([0-9.]+)-LS([0-9.]+)", n)
    if m:
        npins = int(m.group(1))
        L, W, P, LS = (float(m.group(2)), float(m.group(3)),
                       float(m.group(4)), float(m.group(5)))
        if npins == 3:
            pins = [("1", -LS / 2, -P / 2), ("2", -LS / 2, P / 2),
                    ("3", LS / 2, 0.0)]
            return Fp(n, "sot23", 3, L, W, P, LS, False, pins=pins)
        return Fp(n, "sot23", npins, L, W, P, LS, False)

    # ---- LED 直插圆灯 ----
    m = re.match(r"LED-TH_L([0-9.]+)-W([0-9.]+)", n)
    if m:
        L, W = float(m.group(1)), float(m.group(2))
        pitch = 2.54
        pins = [("1", 0.0, -pitch / 2), ("2", 0.0, pitch / 2)]
        return Fp(n, "led", 2, L, W, pitch, pitch, True, pins=pins)

    # ---- 排针 2xN ----
    m = re.match(r"HDR-TH_(\d+)P-P([0-9.]+)-.*R(\d+)-C(\d+)", n)
    if m:
        npins = int(m.group(1))
        P = float(m.group(2))
        rows, cols = int(m.group(3)), int(m.group(4))
        # rows=2 沿 X，cols=32 沿 Y（竖排 81.3mm）
        bl = (rows - 1) * P + 2.0
        bw = (cols - 1) * P + 2.0
        pins = []
        k = 1
        # Odd/Even 编号：1/2 同一 Y 相邻，3/4 下一 Y（KiCad Conn_02xNN_Odd_Even）
        for c in range(cols):
            for r in range(rows):
                pins.append((str(k),
                             -((rows - 1) * P) / 2 + r * P,
                             -((cols - 1) * P) / 2 + c * P))
                k += 1
        return Fp(n, "hdr", npins, bl, bw, P, (cols - 1) * P, True,
                  rows=rows, cols=cols, pins=pins)

    return None


# 兜底：名字认不出来时按"每个器件 3x3mm"保守估计
DEFAULT = Fp("UNKNOWN", "unknown", 2, 3.0, 3.0, 2.54, 2.54, True,
             pins=[("1", -1.27, 0.0), ("2", 1.27, 0.0)])
