"""Generate corrupted ('simulated wrong') MNIST vectors for hardware-vs-model
verification, reusing the project numpy reference model in Simulation/gen_vectors.py.

Three error classes, 3 seeds each (ids 20..28):
  20..22 : sparse pixel noise  (10 random pixels overwritten with random 0..255)
  23..25 : large-area occlusion (a 10x10 block forced to 0 or 255)
  26..28 : full random noise    (all 784 pixels random 0..255)

Base image = vector 0 (a correctly recognised MNIST digit).  For every
corrupted image the numpy model produces the full layer dumps and logits,
which are written to corrupt_ws/x28s/vectors/ and then used as the golden
reference for the gate-level DUT simulation.

This test verifies that the hardware implements the CNN maths exactly for
ARBITRARY inputs; it does NOT require the corrupted image to be recognised.
"""
from __future__ import annotations

import os
import shutil
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(PROJ, "Simulation"))
import gen_vectors as gv  # noqa: E402  (numpy reference: gv.model / gv.write_bytes)

WSRC = os.path.join(PROJ, "weights", "x28s")
WOUT = os.path.join(HERE, "corrupt_ws", "x28s")
VECOUT = os.path.join(WOUT, "vectors")
os.makedirs(VECOUT, exist_ok=True)

WEIGHT_HEX = ["conv1_weight.hex", "conv1_bias.hex", "conv2_weight.hex",
              "conv2_bias.hex", "fc1_weight.hex", "fc1_bias.hex",
              "fc2_weight.hex", "fc2_bias.hex", "qparams.hex"]
for f in WEIGHT_HEX:
    shutil.copyfile(os.path.join(WSRC, f), os.path.join(WOUT, f))

base = gv.rdb(os.path.join(WSRC, "vectors", "img_0.hex")).reshape(28, 28)


def sparse_noise(img, seed, n=10):
    r = np.random.RandomState(seed)
    out = img.copy().reshape(-1)
    for p in r.choice(784, n, replace=False):
        out[p] = r.randint(0, 256)
    return out.reshape(28, 28)


def occlusion(img, y0, x0, val, size=10):
    out = img.copy()
    out[y0:y0 + size, x0:x0 + size] = val
    return out


def full_random(seed):
    return np.random.RandomState(seed).randint(0, 256, (28, 28)).astype(np.uint8)


PLAN = []
for i, seed in enumerate((101, 102, 103)):
    PLAN.append((20 + i, "noise10", sparse_noise(base, seed)))
for i, (y0, x0, v) in enumerate(((8, 8, 0), (5, 12, 255), (15, 4, 0))):
    PLAN.append((23 + i, "occlusion10x10", occlusion(base, y0, x0, v)))
for i, seed in enumerate((201, 202, 203)):
    PLAN.append((26 + i, "random", full_random(seed)))


def write_logits(path, lg):
    with open(path, "w", encoding="ascii", newline="\n") as f:
        for v in lg:
            f.write("%08x\n" % (int(v) & 0xFFFFFFFF))


print("base vector 0 argmax (reference):",
      int(np.argmax(gv.model(base)[5])))
print("id  category          argmax   logits")
for k, cat, img in PLAN:
    c1, p1, c2, p2, fc1, lg = gv.model(img)
    gv.write_bytes(os.path.join(VECOUT, "img_%d.hex" % k), img)
    for name, arr in (("c1", c1), ("p1", p1), ("c2", c2), ("p2", p2), ("fc1", fc1)):
        gv.write_bytes(os.path.join(VECOUT, "exp_%s_%d.hex" % (name, k)), arr)
    write_logits(os.path.join(VECOUT, "logit_%d.hex" % k), lg)
    am = int(np.argmax(lg))
    with open(os.path.join(VECOUT, "meta_%d.txt" % k), "w",
              encoding="ascii", newline="\n") as f:
        f.write("index -1\nlabel -1\nargmax %d\n" % am)
    print("%2d  %-16s %2d   %s" % (k, cat, am, [int(x) for x in lg]))
print("corrupt vector root:", WOUT)
