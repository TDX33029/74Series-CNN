# -*- coding: utf-8 -*-
"""Render the 7-layer datapath of one vector from HARDWARE DUT dumps.

Every pixel in the output comes from ``dump_*.hex`` produced by the ModelSim
run of the 72-board netlist -- nothing is recomputed here.  That is the point:
the picture is evidence, not an illustration.

Layout (single PNG):
    row 0 : input image (28x28)          |  final logits bar chart + verdict
    row 1 : C1 activations (8ch, 24x24)
    row 2 : P1 activations (8ch, 12x12)
    row 3 : C2 activations (16ch, 10x10)
    row 4 : P2 activations (16ch, 5x5)
    row 5 : FC1 (32 neurons)             |  hardware-vs-reference diff = 0

Usage:
    python host/render_layers.py --run Simulation5/projects/joint --vec 0 \
        --out Simulation5/host/out/layers_v0.png
"""
from __future__ import annotations

import argparse
import os
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFont

LAYERS = [
    ("INPUT", 784, "input 28x28"),
    ("C1OUT", 4608, "conv1  8ch 24x24"),
    ("P1OUT", 1152, "pool1  8ch 12x12"),
    ("C2OUT", 1600, "conv2 16ch 10x10"),
    ("P2OUT", 400, "pool2 16ch 5x5"),
    ("FC1OUT", 32, "fc1   32 neurons"),
    ("FC2LOG", 40, "fc2   10 logits"),
]

f_tiny_global = None
BG = (18, 20, 26)
FG = (232, 236, 244)
MUTED = (128, 138, 154)
ACCENT = (90, 200, 255)
OK = (80, 220, 130)
BAD = (255, 105, 105)


def find_font(size):
    for name in ("msyh.ttc", "msyhbd.ttc", "simhei.ttf", "arial.ttf",
                 "DejaVuSans.ttf"):
        for root in (r"C:\Windows\Fonts", "/usr/share/fonts/truetype/dejavu"):
            p = os.path.join(root, name)
            if os.path.exists(p):
                try:
                    return ImageFont.truetype(p, size)
                except Exception:
                    pass
    return ImageFont.load_default()


def read_hex_bytes(path):
    return np.array([int(x, 16) for x in open(path) if x.strip()], dtype=np.uint8)


def load_vector(run_dir, v):
    """Return the 6 layer arrays + 10 logits, read straight from the dumps."""
    d = {}
    for name, n, _ in LAYERS:
        p = os.path.join(run_dir, "dump_%s_%d.hex" % (name, v))
        if not os.path.exists(p):
            raise SystemExit("missing dump: %s" % p)
        d[name] = read_hex_bytes(p)
    for name, n, _ in LAYERS:
        if len(d[name]) != n:
            raise SystemExit("%s has %d bytes, expected %d"
                             % (name, len(d[name]), n))
    logits = np.array(struct.unpack("<10i", d["FC2LOG"].tobytes()),
                      dtype=np.int64)
    return {
        "INPUT": d["INPUT"].reshape(28, 28),
        "C1OUT": d["C1OUT"].reshape(8, 24, 24),
        "P1OUT": d["P1OUT"].reshape(8, 12, 12),
        "C2OUT": d["C2OUT"].reshape(16, 10, 10),
        "P2OUT": d["P2OUT"].reshape(16, 5, 5),
        "FC1OUT": d["FC1OUT"].reshape(32),
        "logits": logits,
    }


def load_reference(vec_dir, v):
    p = os.path.join(vec_dir, "logit_%d.hex" % v)
    if not os.path.exists(p):
        return None
    out = []
    for ln in open(p):
        if not ln.strip():
            continue
        u = int(ln.strip(), 16)
        out.append(u - (1 << 32) if u >= (1 << 31) else u)
    return np.array(out, dtype=np.int64)


def load_label(vec_dir, v):
    p = os.path.join(vec_dir, "meta_%d.txt" % v)
    if not os.path.exists(p):
        return None
    for ln in open(p):
        if ln.startswith("label"):
            try:
                n = int(ln.split()[1])
            except Exception:
                return None
            return n if n >= 0 else None
    return None


def scaled_gray(arr, target_w, target_h, nearest=True):
    a = arr.astype(np.float32)
    lo, hi = float(a.min()), float(a.max())
    if hi > lo:
        a = (a - lo) / (hi - lo)
    else:
        a = np.zeros_like(a)
    img = Image.fromarray((a * 255.0).astype(np.uint8), mode="L")
    resample = Image.NEAREST if nearest else Image.BICUBIC
    return img.resize((target_w, target_h), resample).convert("RGB")


def heat(arr):
    """uint8 -> RGB using a blue->cyan->yellow->red ramp."""
    a = arr.astype(np.float32)
    lo, hi = float(a.min()), float(a.max())
    a = (a - lo) / (hi - lo) if hi > lo else np.zeros_like(a)
    r = np.clip(1.6 * a - 0.25, 0, 1)
    g = np.clip(1.8 * a - 0.15, 0, 1) * np.clip(1.7 - 1.6 * a, 0, 1)
    b = np.clip(1.25 - 1.7 * a, 0, 1)
    rgb = np.stack([r, g, b], axis=-1)
    return Image.fromarray((rgb * 255).astype(np.uint8), mode="RGB")


def paste_channels(canvas, x, y, arr3d, box_w, gap=4, cols=None,
                   label_f=None, title="", show_index=True):
    """Draw every channel of a (C,H,W) tensor as a heat map.

    ``box_w`` is the WIDTH IN PIXELS of one channel tile; the tile height
    follows the tensor aspect ratio.  A per-pixel factor (the previous
    approach) collapsed 24x24 maps to 14 px because 24*0.55 truncated to 13.
    """
    C, Hh, Ww = arr3d.shape
    if cols is None:
        cols = min(C, 8)
    rows = (C + cols - 1) // cols
    tw = max(8, int(box_w))
    th = max(8, int(round(tw * Hh / float(Ww))))
    draw = ImageDraw.Draw(canvas)
    if title:
        draw.text((x, y), title, font=label_f, fill=MUTED)
        y += 18
    for c in range(C):
        r, cc = divmod(c, cols)
        px0 = x + cc * (tw + gap)
        py0 = y + r * (th + gap + (12 if show_index else 0))
        canvas.paste(heat(arr3d[c]).resize((tw, th), Image.NEAREST), (px0, py0))
        if show_index:
            draw.text((px0 + 2, py0 + th + 1), "ch%d" % c, font=f_tiny_global,
                      fill=(96, 104, 120))
    row_h = th + (12 if show_index else 0)
    return cols * (tw + gap) - gap, rows * (row_h + gap) - gap


def render(run_dir, vec_dir, v, out_path):
    data = load_vector(run_dir, v)
    ref = load_reference(vec_dir, v)
    label = load_label(vec_dir, v)
    logits = data["logits"]
    pred = int(np.argmax(logits))

    W = 1800
    H = 1700
    canvas = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(canvas)
    f_big = find_font(30)
    f_mid = find_font(20)
    f_small = find_font(15)
    f_tiny = find_font(13)
    global f_tiny_global
    f_tiny_global = find_font(11)

    # ---- title ----
    title = "74-Series CNN  -  hardware datapath, vector %d" % v
    draw.text((28, 18), title, font=f_big, fill=FG)
    sub = ("every pixel below is read from the ModelSim dump of the 72-board "
           "netlist (not recomputed)")
    draw.text((30, 54), sub, font=f_tiny, fill=MUTED)

    # ---- left column: input ----
    x0, y0 = 30, 92
    draw.text((x0, y0 - 20), "INPUT (28x28)", font=f_small, fill=ACCENT)
    inp = Image.fromarray(data["INPUT"], mode="L").resize((224, 224),
                                                          Image.NEAREST)
    canvas.paste(inp.convert("RGB"), (x0, y0))
    draw.rectangle([x0, y0, x0 + 223, y0 + 223], outline=(60, 66, 80))

    # ---- middle: C1 ----
    x1 = 290
    paste_channels(canvas, x1, y0 - 18, data["C1OUT"], 74, gap=10, cols=4,
                   label_f=f_small, title="C1  conv1  8ch x 24x24")

    # ---- right: logits + verdict ----
    bx = 1140
    draw.text((bx, y0 - 20), "FC2 LOGITS (int32)", font=f_small, fill=ACCENT)
    top = max(1, int(np.abs(logits).max()))
    bar_h = 20
    for i in range(10):
        y = y0 + i * (bar_h + 8)
        v_ = int(logits[i])
        frac = abs(v_) / top
        wpx = int(frac * 300)
        col = OK if i == pred else (70, 120, 160)
        if v_ < 0:
            draw.rectangle([bx + 30, y, bx + 30 + wpx, y + bar_h], fill=(140, 70, 70))
        else:
            draw.rectangle([bx + 30, y, bx + 30 + wpx, y + bar_h], fill=col)
        draw.text((bx, y + 2), "%d" % i, font=f_small, fill=FG)
        draw.text((bx + 36 + wpx, y + 2), "%7d" % v_, font=f_tiny, fill=MUTED)

    # verdict box
    vy = y0 + 10 * (bar_h + 8) + 14
    draw.rectangle([bx, vy, bx + 370, vy + 96], outline=(60, 66, 80))
    draw.text((bx + 12, vy + 8), "PREDICTION", font=f_tiny, fill=MUTED)
    draw.text((bx + 12, vy + 26), "digit %d" % pred, font=f_big, fill=OK)
    if label is not None:
        good = (pred == label)
        draw.text((bx + 12, vy + 62), "true label %d  ->  %s"
                  % (label, "CORRECT" if good else "WRONG"),
                  font=f_small, fill=OK if good else BAD)
    else:
        draw.text((bx + 12, vy + 62), "(no ground-truth label)",
                  font=f_small, fill=MUTED)

    # hardware vs reference
    yy = vy + 112
    draw.text((bx, yy), "hardware vs reference", font=f_tiny, fill=MUTED)
    if ref is None:
        draw.text((bx, yy + 20), "no reference data", font=f_small, fill=MUTED)
    else:
        same = bool(np.array_equal(logits, ref))
        draw.text((bx, yy + 20),
                  "10/10 logits bit-exact" if same else "MISMATCH",
                  font=f_small, fill=OK if same else BAD)

    # ---- lower rows ----
    y2 = 400
    paste_channels(canvas, 30, y2 - 18, data["P1OUT"], 78, gap=8, cols=8,
                   label_f=f_small, title="P1  pool1  8ch x 12x12")

    y3 = 640
    paste_channels(canvas, 30, y3 - 18, data["C2OUT"], 74, gap=8, cols=8,
                   label_f=f_small, title="C2  conv2  16ch x 10x10")

    y4 = 900
    paste_channels(canvas, 30, y4 - 18, data["P2OUT"], 120, gap=10, cols=8,
                   label_f=f_small, title="P2  pool2  16ch x 5x5")

    # ---- FC1 ----
    y5 = 1290
    draw.text((30, y5 - 22), "FC1  32 neurons", font=f_small, fill=ACCENT)
    fc1 = data["FC1OUT"]
    top1 = max(1, int(fc1.max()))
    for i in range(32):
        col = i % 16
        row = i // 16
        bx_ = 30 + col * 62
        by_ = y5 + row * 100
        h = int(fc1[i] / top1 * 70)
        draw.rectangle([bx_, by_ + 70 - h, bx_ + 38, by_ + 70],
                       fill=(70, 150, 210))
        draw.rectangle([bx_, by_ + 70, bx_ + 38, by_ + 70], outline=(50, 56, 70))
        draw.text((bx_ + 8, by_ + 74), str(int(fc1[i])), font=f_tiny,
                  fill=MUTED)

    # ---- footer ----
    fy = H - 34
    draw.line([28, fy - 8, W - 28, fy - 8], fill=(44, 48, 60))
    foot = ("source: Simulation5/projects/joint/run_v%d/dump_*.hex   "
            "|  netlist: 2026-12-06 official-bridge Protel2 export, 72 boards"
            % v)
    draw.text((30, fy), foot, font=f_tiny, fill=MUTED)

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    canvas.save(out_path)
    print("wrote %s  (%dx%d)" % (out_path, W, H))
    return pred, logits, label, ref


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="Simulation5/projects/joint",
                    help="directory holding run_v<N>/ subdirectories")
    ap.add_argument("--vec", type=int, default=0)
    ap.add_argument("--refs", default="weights/x28s/vectors")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    run_dir = os.path.join(a.run, "run_v%d" % a.vec)
    out = a.out or os.path.join("Simulation5", "host", "out",
                                "layers_v%d.png" % a.vec)
    pred, logits, label, ref = render(run_dir, a.refs, a.vec, out)
    print("predicted digit:", pred,
          "| true:", label,
          "| logits match reference:", None if ref is None
          else bool(np.array_equal(logits, ref)))


if __name__ == "__main__":
    main()
