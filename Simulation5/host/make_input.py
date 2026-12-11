# -*- coding: utf-8 -*-
"""Convert an image into the 28x28 / 0-255 grayscale hex file that the
74-series CNN netlist loads into INPUT_SRAM.

The netlist's testbench does ``$readmemh("vectors/img_<N>.hex", payload)`` and
then writes ``payload[0..783]`` into the INPUT_SRAM one byte at a time over the
real H_LOAD_nWE handshake.  So the file must be exactly 784 lines of two hex
digits, row-major, one byte per pixel, 0 = black .. 255 = white.

That is the SAME format MNIST uses (the official MNIST files are 28x28 uint8,
0 = white background, 255 = black ink), except this netlist was trained and
simulated with 0 = black.  ``--invert`` flips it if your source is a photo of
black ink on white paper.

Examples
--------
    # a PNG/JPG photo of a handwritten digit
    python make_input.py digit.png --out vectors/img_100.hex --label 7

    # an official MNIST idx file, take image #3
    python make_input.py t10k-images-idx3-ubyte --mnist --index 3 \
        --out vectors/img_100.hex --label 0

    # quick ASCII preview without writing anything
    python make_input.py digit.png --preview

    # sanity check: re-read an existing hex and print it
    python make_input.py --inspect vectors/img_0.hex
"""
from __future__ import annotations

import argparse
import os
import struct
import sys

import numpy as np

SIZE = 28
NPIX = SIZE * SIZE


# --------------------------------------------------------------------------
# sources
# --------------------------------------------------------------------------
def detect_polarity(a):
    """True when the picture is dark ink on a light background (white paper).

    The netlist wants 0 = background, 255 = ink.  A photo of paper is the other
    way round, so it has to be flipped.  A hand-drawn 28x28 sample is usually
    already white-on-black and must NOT be flipped.

    A digit is always centred, so the 2-pixel rim is almost pure background --
    that makes the rim median a reliable polarity probe.
    """
    rim = np.concatenate([a[:2].ravel(), a[-2:].ravel(),
                          a[:, :2].ravel(), a[:, -2:].ravel()])
    return float(np.median(rim)) > 127.0


def load_image(path, invert=True, crop=True, pad=4, info=None):
    """Load any image Pillow understands and reduce it to 28x28 uint8.

    ``invert=True`` (the default) means "the source is dark ink on white
    paper", which is how photos, scans and most drawing tools produce a digit.
    Pass ``invert=False`` for a sample that is already light-on-dark, or
    ``invert=None`` to probe the border and decide automatically.

    ``info`` is an optional dict that receives what was decided, so the caller
    can print it.
    """
    from PIL import Image, ImageOps

    im = Image.open(path)
    im = ImageOps.exif_transpose(im)          # honour phone rotation
    im = im.convert("L")                       # 8-bit grayscale

    def rim_median(arr):
        return float(np.median(np.concatenate(
            [arr[:2].ravel(), arr[-2:].ravel(),
             arr[:, :2].ravel(), arr[:, -2:].ravel()])))

    def decide(arr):
        if invert is None:
            flip = detect_polarity(arr)
            how = "auto"
        else:
            flip = bool(invert)
            how = "default" if invert else "forced"
        if info is not None:
            info["inverted"] = flip
            info["polarity_how"] = how
            info["rim_median"] = rim_median(arr)
        return (255 - arr) if flip else arr

    # Already 28x28 -> it IS a training-style sample, use the pixels verbatim.
    # Cropping/rescaling it here would silently distort an image that is
    # already in the exact format the netlist expects.
    if im.size == (SIZE, SIZE):
        return decide(np.array(im, dtype=np.uint8))

    arr = decide(np.array(im, dtype=np.uint8))

    # ---- MNIST normalisation -------------------------------------------
    # The training set was built like this: find the ink bounding box, scale
    # its LONG side to 20 px preserving aspect, paste into a 28x28 black
    # canvas, then shift so the ink's centre of mass sits at the centre.
    # Doing anything else (e.g. scaling the whole photo to 28x28) makes the
    # stroke far too thick and the netlist sees a digit it was never trained
    # on.
    ink = arr > 32
    if crop and ink.any():
        ys, xs = np.where(ink)
        arr = arr[ys.min():ys.max() + 1, xs.min():xs.max() + 1]

    h, w = arr.shape
    box = SIZE - 2 * pad                      # 24 by default, ink <= 20 px
    scale = box / float(max(h, w))
    nh, nw = max(1, int(round(h * scale))), max(1, int(round(w * scale)))
    small = np.array(Image.fromarray(arr, "L").resize((nw, nh), Image.LANCZOS),
                     dtype=np.uint8)

    canvas = np.zeros((SIZE, SIZE), dtype=np.uint8)
    oy, ox = (SIZE - nh) // 2, (SIZE - nw) // 2
    canvas[oy:oy + nh, ox:ox + nw] = small

    # centre of mass correction (MNIST does this too)
    if canvas.sum() > 0:
        ys, xs = np.nonzero(canvas)
        wts = canvas[ys, xs].astype(np.float64)
        cy = (ys * wts).sum() / wts.sum()
        cx = (xs * wts).sum() / wts.sum()
        dy, dx = int(round(13.5 - cy)), int(round(13.5 - cx))
        canvas = np.roll(np.roll(canvas, dy, axis=0), dx, axis=1)

    return canvas


def load_mnist(path, index):
    """Read image #index out of an official MNIST idx3-ubyte file."""
    with open(path, "rb") as f:
        magic, n, rows, cols = struct.unpack(">IIII", f.read(16))
        if magic != 2051:
            raise SystemExit("%s is not an MNIST image file (magic %#x)"
                             % (path, magic))
        if not 0 <= index < n:
            raise SystemExit("index %d out of range (file has %d)" % (index, n))
        f.seek(16 + index * rows * cols)
        raw = f.read(rows * cols)
    if (rows, cols) != (SIZE, SIZE):
        raise SystemExit("expected 28x28, got %dx%d" % (rows, cols))
    return np.frombuffer(raw, dtype=np.uint8).copy()


# --------------------------------------------------------------------------
# output
# --------------------------------------------------------------------------
def write_hex(a, path):
    """784 lines, two upper-case hex digits, CRLF -- byte-identical in shape to
    the img_*.hex files the existing testbench already reads."""
    assert a.shape == (SIZE, SIZE), a.shape
    flat = a.reshape(-1)
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with open(path, "wb") as f:
        for v in flat:
            f.write(b"%02X\r\n" % int(v))
    return len(flat)


def read_hex(path):
    vals = [int(x, 16) for x in open(path) if x.strip()]
    if len(vals) != NPIX:
        raise SystemExit("%s has %d values, expected %d" % (path, len(vals), NPIX))
    return np.array(vals, dtype=np.uint8).reshape(SIZE, SIZE)


# --------------------------------------------------------------------------
# preview
# --------------------------------------------------------------------------
#  The ASCII ramp that used to live here has been removed.  A 28x28 character
#  picture is unreadable and hides exactly the mistakes that matter (wrong
#  polarity, a cropped stroke).  Use render_input.py, which draws the same 784
#  bytes as a grid with the value printed in every cell.
def show(a, title=""):
    """One-line numeric summary of a 28x28 array."""
    if title:
        print(title)
    nz = int((a > 0).sum())
    print("nonzero %d/%d   min %d   max %d   mean %.1f"
          % (nz, NPIX, int(a.min()), int(a.max()), float(a.mean())))


def write_meta(path, index, label, argmax=None):
    """Same shape as the existing meta_<N>.txt so the acceptance script can
    read it.  ``label`` is the MNIST ground truth; ``argmax`` is what the
    netlist is expected to answer (usually the same digit)."""
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("index %d\n" % index)
        f.write("label %d\n" % label)
        f.write("argmax %d\n" % (label if argmax is None else argmax))


# --------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(
        description="image -> 28x28 0-255 hex for the 74-series CNN netlist")
    ap.add_argument("source", nargs="?", help="image file, or MNIST idx file with --mnist")
    ap.add_argument("--mnist", action="store_true", help="source is an MNIST idx3-ubyte file")
    ap.add_argument("--index", type=int, default=0, help="which MNIST image (default 0)")
    ap.add_argument("--out", help="write the hex here (e.g. vectors/img_100.hex)")
    ap.add_argument("--meta", help="also write a meta_<N>.txt beside the hex")
    ap.add_argument("--label", type=int, default=None, help="ground-truth digit 0..9")
    ap.add_argument("--argmax", type=int, default=None,
                    help="expected netlist answer, if different from --label")
    ap.add_argument("--invert", dest="invert", action="store_true", default=True,
                    help="source is dark ink on white paper (DEFAULT)")
    ap.add_argument("--no-invert", dest="invert", action="store_false",
                    help="source is already light ink on a dark background")
    ap.add_argument("--auto-invert", dest="invert", action="store_const",
                    const=None,
                    help="probe the image border and pick the polarity")
    ap.add_argument("--no-crop", action="store_true",
                    help="do not crop to the ink bounding box")
    ap.add_argument("--pad", type=int, default=4,
                    help="black border in px; 4 gives the MNIST 20x20 ink box (default 4)")
    ap.add_argument("--preview", action="store_true", help="print ASCII art and exit")
    ap.add_argument("--png", metavar="PATH",
                    help="also write the labelled 28x28 grid (see render_input.py)")
    ap.add_argument("--inspect", metavar="HEX", help="read an existing hex and print it")
    a = ap.parse_args()

    if a.inspect:
        show(read_hex(a.inspect), "=== %s ===" % a.inspect)
        return 0

    if not a.source:
        ap.error("need a source file (or --inspect)")

    if a.mnist:
        img = load_mnist(a.source, a.index)
        info = None
    else:
        info = {}
        img = load_image(a.source, invert=a.invert, crop=not a.no_crop,
                         pad=a.pad, info=info)
        print("polarity: %s -> %s"
              % ({"default": "default, white paper / black ink",
                  "forced": "forced, dark background",
                  "auto": "auto (border median %.0f)" % info["rim_median"]}[
                     info["polarity_how"]],
                 "INVERTED" if info["inverted"] else "as-is"))

    show(img, "=== %s ===" % (a.source if not a.mnist
                              else "%s[%d]" % (a.source, a.index)))

    if int((img > 0).sum()) == 0:
        print("\n!! WARNING: this image has NO ink at all -- every pixel is 0.")
        print("   Either the source is blank, or the polarity is wrong.")
        print("   Try the other one: %s"
              % ("--no-invert" if (info and info["inverted"]) else "--invert"))
        print("   The netlist will still run, but the answer will be meaningless.")

    if a.preview:
        return 0

    if not a.out:
        ap.error("--out is required unless --preview/--inspect")

    n = write_hex(img, a.out)
    print("\nwrote %s  (%d bytes of pixel data, %d lines)" % (a.out, n, n))

    if a.meta:
        if a.label is None:
            ap.error("--meta needs --label")
        write_meta(a.meta, a.index, a.label, a.argmax)
        print("wrote %s  (label %d)" % (a.meta, a.label))

    if a.png:
        # Draw the exact bytes just written, so the picture can be eyeballed
        # before committing 30 s of simulation to them.
        import subprocess
        here = os.path.dirname(os.path.abspath(__file__))
        cmd = [sys.executable, os.path.join(here, "render_input.py"),
               "--hex", a.out, "--out", a.png]
        if not a.mnist:
            cmd += ["--compare", "--source-for-compare", a.source]
        subprocess.call(cmd)

    print("\nnext: point the testbench at it, e.g.")
    print("  vsim -c -do \"run -all; quit -f\" tb_numeric +nvec=1 +vfirst=%d "
          "+wbase=<dir containing vectors/img_%d.hex>/" % (a.index, a.index))
    return 0


if __name__ == "__main__":
    sys.exit(main())
