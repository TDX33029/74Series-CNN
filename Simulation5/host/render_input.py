# -*- coding: utf-8 -*-
"""Render the 28x28 input the netlist actually receives, with the grey level
of every pixel printed on it.

The ASCII preview in make_input.py is fine for a quick sanity check but it is
unreadable when you want to know *what the netlist saw*.  This script draws the
exact 784 bytes as a grid: each cell is filled with the pixel's grey level and
labelled with its 0-255 value, so a mis-polarised or mis-cropped image is
obvious at a glance.

Outputs one PNG per call, plus optionally a side-by-side comparison of the
source image and the 28x28 reduction.

Usage
-----
    # what does the netlist see for this photo?
    python render_input.py photo.png --out out/input.png

    # compare the original against the reduction
    python render_input.py photo.png --compare --out out/input.png

    # re-render an existing hex (no image conversion involved)
    python render_input.py --hex .work_image/vectors/img_0.hex --out out/input.png

    # force a polarity instead of auto-detecting
    python render_input.py photo.png --invert --out out/input.png

The grey level shown is the byte that goes into INPUT_SRAM: 0 = background
(black in the netlist's convention), 255 = full ink.
"""
from __future__ import annotations

import argparse
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

SIZE = 28
NPIX = SIZE * SIZE

# ---- palette (matches render_layers.py so the two look like one tool) -----
BG      = (18, 20, 26)
FG      = (232, 236, 244)
MUTED   = (128, 138, 154)
ACCENT  = (90, 200, 255)
GRID    = (58, 64, 78)
LABEL_L = (24, 26, 32)      # label on a bright cell
LABEL_D = (232, 236, 244)   # label on a dark cell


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


def cell_font(size):
    """A small monospace font so the 3-digit numbers line up."""
    for name in ("consola.ttf", "cour.ttf", "DejaVuSansMono.ttf",
                 "arial.ttf", "DejaVuSans.ttf"):
        for root in (r"C:\Windows\Fonts", "/usr/share/fonts/truetype/dejavu"):
            p = os.path.join(root, name)
            if os.path.exists(p):
                try:
                    return ImageFont.truetype(p, size)
                except Exception:
                    pass
    return ImageFont.load_default()


def draw_grid(a, cell=34, show_values=True, title=None):
    """Draw the 28x28 array as a labelled grid.  Returns a PIL image."""
    pad_l, pad_t, pad_r, pad_b = 46, 34, 14, 30
    w = pad_l + SIZE * cell + pad_r
    h = pad_t + SIZE * cell + pad_b

    im = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(im)

    f_title = find_font(15)
    f_num = cell_font(max(9, int(cell * 0.36)))
    f_axis = find_font(11)

    if title:
        d.text((pad_l, 8), title, font=f_title, fill=FG)

    # ---- column ruler (0..27) -------------------------------------------
    for c in range(SIZE):
        if c % 5 == 0 or c == SIZE - 1:
            x = pad_l + c * cell + cell // 2
            d.text((x - 4, pad_t - 14), str(c), font=f_axis, fill=MUTED)

    # ---- row ruler -------------------------------------------------------
    for r in range(SIZE):
        if r % 5 == 0 or r == SIZE - 1:
            y = pad_t + r * cell + cell // 2
            d.text((8, y - 6), str(r), font=f_axis, fill=MUTED)

    # ---- cells -----------------------------------------------------------
    for r in range(SIZE):
        for c in range(SIZE):
            v = int(a[r, c])
            x0 = pad_l + c * cell
            y0 = pad_t + r * cell
            x1, y1 = x0 + cell - 1, y0 + cell - 1

            # the byte IS the grey level: 0 -> black, 255 -> white
            d.rectangle([x0, y0, x1, y1], fill=(v, v, v),
                        outline=GRID if v < 128 else None)

            if show_values and cell >= 20:
                txt = "%d" % v
                col = LABEL_D if v < 128 else LABEL_L
                # centre the text in the cell
                tb = d.textbbox((0, 0), txt, font=f_num)
                tw, th = tb[2] - tb[0], tb[3] - tb[1]
                d.text((x0 + (cell - 1 - tw) / 2 - tb[0],
                        y0 + (cell - 1 - th) / 2 - tb[1]),
                       txt, font=f_num, fill=col)

    # ---- caption ---------------------------------------------------------
    d.text((pad_l, h - pad_b + 6),
           "cell grey = byte sent to INPUT_SRAM   0 = background   255 = full ink",
           font=f_axis, fill=MUTED)
    return im


def draw_compare(src_path, a, cell=34):
    """Source image on the left, the 28x28 reduction on the right."""
    grid = draw_grid(a, cell=cell, show_values=True,
                     title="28x28 input actually loaded into INPUT_SRAM")

    # Left panel: the original, scaled UP to roughly the grid's height so a
    # 28x28 source is still legible.  nearest-neighbour keeps a pixel-art
    # sample crisp instead of blurring it into mush.
    target_h = grid.height - 34
    orig = Image.open(src_path)
    try:
        from PIL import ImageOps
        orig = ImageOps.exif_transpose(orig)
    except Exception:
        pass
    orig = orig.convert("L")
    scale = target_h / float(orig.height)
    ow = max(1, int(orig.width * scale))
    oh = max(1, int(orig.height * scale))
    method = Image.NEAREST if orig.width < 100 else Image.LANCZOS
    orig_small = orig.resize((ow, oh), method).convert("RGB")

    gap = 30
    head = 40
    W = 20 + ow + gap + grid.width + 20
    H = head + max(grid.height, orig_small.height) + 14
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    f = find_font(15)

    d.text((20, 12), "source image (%dx%d)" % (orig.width, orig.height),
           font=f, fill=FG)
    d.text((20 + ow + gap, 12), "what the netlist receives", font=f, fill=FG)
    im.paste(orig_small, (20, head))
    # a thin frame so a white-background source does not melt into the canvas
    d.rectangle([19, head - 1, 19 + ow, head + oh], outline=GRID)
    im.paste(grid, (20 + ow + gap, head))
    return im


def load_any(path, invert=None, crop=True, pad=4, info=None):
    """Reuse make_input's converter so the render matches the netlist exactly."""
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    import make_input as M
    return M.load_image(path, invert=invert, crop=crop, pad=pad, info=info)


def main():
    ap = argparse.ArgumentParser(
        description="draw the 28x28 bytes the netlist receives, with values")
    ap.add_argument("source", nargs="?", help="image file to convert")
    ap.add_argument("--hex", help="render an existing 784-line hex instead")
    ap.add_argument("--out", default=None, help="output PNG (default: beside the source)")
    ap.add_argument("--compare", action="store_true",
                    help="also show the source image next to the reduction")
    ap.add_argument("--source-for-compare", metavar="IMG", default=None,
                    help="with --hex: use this image as the left panel of --compare")
    ap.add_argument("--invert", dest="invert", action="store_true", default=None,
                    help="force dark-ink-on-light-paper polarity")
    ap.add_argument("--no-invert", dest="invert", action="store_false",
                    help="force light-ink-on-dark polarity")
    ap.add_argument("--no-crop", action="store_true",
                    help="do not crop to the ink bounding box")
    ap.add_argument("--pad", type=int, default=4,
                    help="black border in px (default 4 => MNIST 20x20 ink box)")
    ap.add_argument("--cell", type=int, default=34,
                    help="cell size in pixels (default 34; <20 hides the numbers)")
    ap.add_argument("--no-values", action="store_true",
                    help="draw the grid without printing every value")
    ap.add_argument("--print-matrix", action="store_true",
                    help="also dump the 28x28 values to stdout as text")
    a = ap.parse_args()

    if a.hex:
        here = os.path.dirname(os.path.abspath(__file__))
        if here not in sys.path:
            sys.path.insert(0, here)
        import make_input as M
        arr = M.read_hex(a.hex)
        title = os.path.basename(a.hex)
        info = None
        src = a.source_for_compare
    elif a.source:
        if not os.path.exists(a.source):
            raise SystemExit("no such image: %s" % a.source)
        info = {}
        arr = load_any(a.source, invert=a.invert, crop=not a.no_crop,
                       pad=a.pad, info=info)
        title = os.path.basename(a.source)
        src = a.source
    else:
        ap.error("give an image file or --hex")

    if info:
        print("polarity      : %s  (rim median %.0f)  -> %s"
              % (info["polarity_how"], info["rim_median"],
                 "INVERTED (white paper)" if info["inverted"]
                 else "as-is (dark background)"))
    print("ink pixels    : %d/%d   min %d   max %d   mean %.1f"
          % (int((arr > 0).sum()), NPIX, int(arr.min()), int(arr.max()),
             float(arr.mean())))

    if a.print_matrix:
        print()
        print("     " + "".join("%4d" % c for c in range(SIZE)))
        for r in range(SIZE):
            print("%4d " % r + "".join("%4d" % int(arr[r, c]) for c in range(SIZE)))

    if a.compare and src:
        im = draw_compare(src, arr, cell=a.cell)
    else:
        im = draw_grid(arr, cell=a.cell, show_values=not a.no_values,
                       title="%s  ->  28x28 loaded into INPUT_SRAM" % title)

    out = a.out
    if not out:
        stem = os.path.splitext(os.path.basename(a.hex or a.source))[0]
        out = os.path.join(os.path.dirname(os.path.abspath(a.hex or a.source)),
                           "%s_28x28.png" % stem)
    os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
    im.save(out)
    print("wrote         : %s  (%dx%d)" % (out, im.width, im.height))
    return 0


if __name__ == "__main__":
    sys.exit(main())
