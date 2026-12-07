# -*- coding: utf-8 -*-
"""Vectorised batch version of the V2 int8 reference model + accuracy test.

Mathematically identical to Simulation/gen_vectors.py::model(), but processes
the whole MNIST test set at once instead of 10000 x Python loops.  Before any
accuracy number is produced it asserts bit-exact agreement with the golden
logits of vectors 0..7, so the fast path cannot silently diverge from the
proven reference.

Usage:  cd Simulation && python -I measure_accuracy.py
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_vectors as G  # noqa: E402

W = G.W
VEC = G.VEC


def load_all():
    w1 = G.int8s(G.loads(os.path.join(W, "conv1_weight.hex"))).reshape(8, 5, 5)
    w2 = G.int8s(G.loads(os.path.join(W, "conv2_weight.hex"))).reshape(16, 8, 3, 3)
    wf = G.int8s(G.loads(os.path.join(W, "fc1_weight.hex"))).reshape(32, 400)
    w2f = G.int8s(G.loads(os.path.join(W, "fc2_weight.hex"))).reshape(10, 32)
    return w1, w2, wf, w2f


def model_batch(imgs):
    """imgs: (N, 784) uint8 -> logits (N, 10) int32.  Same arithmetic as
    gen_vectors.model(): int32 accumulate, arithmetic >>S, clamp to 0..255."""
    w1, w2, wf, w2f = load_all()
    N = imgs.shape[0]
    x = imgs.astype(np.int32).reshape(N, 28, 28)

    # conv1: 8 oc, 5x5 valid -> 24x24, S=9
    c1 = np.zeros((N, 8, 24, 24), dtype=np.int32)
    for oc in range(8):
        acc = np.zeros((N, 24, 24), dtype=np.int32)
        for dy in range(5):
            for dx in range(5):
                acc += x[:, dy:dy + 24, dx:dx + 24] * int(w1[oc, dy, dx])
        np.maximum(acc >> 9, 0, out=acc)
        np.minimum(acc, 255, out=acc)
        c1[:, oc] = acc

    # pool1: 2x2 max -> 12x12
    p1 = c1.reshape(N, 8, 12, 2, 12, 2).max(axis=(3, 5))

    # conv2: 16 oc x 8 ic, 3x3 valid -> 10x10, S=10
    c2 = np.zeros((N, 16, 10, 10), dtype=np.int32)
    for oc in range(16):
        acc = np.zeros((N, 10, 10), dtype=np.int32)
        for ic in range(8):
            for dy in range(3):
                for dx in range(3):
                    acc += p1[:, ic, dy:dy + 10, dx:dx + 10] * int(w2[oc, ic, dy, dx])
        np.maximum(acc >> 10, 0, out=acc)
        np.minimum(acc, 255, out=acc)
        c2[:, oc] = acc

    # pool2: 2x2 max -> 5x5, flatten 400
    p2 = c2.reshape(N, 16, 5, 2, 5, 2).max(axis=(3, 5)).reshape(N, 400)

    # fc1: 32 x 400, S=9 (int32 accumulate)
    acc = p2.astype(np.int32) @ wf.T.astype(np.int32)
    fc1 = np.minimum(np.maximum(acc >> 9, 0), 255)

    # fc2: 10 x 32, raw int32
    logits = fc1 @ w2f.T.astype(np.int32)
    return logits.astype(np.int32)


def self_check():
    """Golden logits for v0..v7 must be reproduced bit-exactly."""
    imgs = np.array([G.rdb(os.path.join(VEC, "img_%d.hex" % v))
                     for v in range(8)])
    lg = model_batch(imgs)
    for v in range(8):
        ref = []
        for ln in open(os.path.join(VEC, "logit_%d.hex" % v)):
            u = int(ln.strip(), 16)
            ref.append(u - (1 << 32) if u >= (1 << 31) else u)
        if list(lg[v]) != ref:
            print("SELF-CHECK FAILED at vector %d" % v)
            print("  got", list(lg[v]))
            print("  ref", ref)
            return False
    print("self-check: fast model reproduces v0..v7 logits bit-exactly")
    return True


def main():
    if not self_check():
        print("ABORT: the fast path does not match the proven reference.")
        return 1

    imgs, lab = G.mnist_test_images()
    N = len(imgs)
    print("MNIST test images: %d" % N)

    logits = model_batch(imgs.reshape(N, -1))
    pred = logits.argmax(axis=1).astype(np.int64)
    true = lab.astype(np.int64)

    correct = int((pred == true).sum())
    acc = 100.0 * correct / N

    print()
    print("=" * 58)
    print("OVERALL ACCURACY: %d/%d = %.2f%%" % (correct, N, acc))
    print("=" * 58)
    print()
    print("per-digit recall:")
    for d in range(10):
        m = true == d
        n = int(m.sum())
        k = int(((pred == d) & m).sum())
        print("  digit %d : %5d/%-5d = %5.1f%%" % (d, k, n, 100.0 * k / n))

    conf = np.zeros((10, 10), dtype=np.int64)
    for t in range(10):
        m = true == t
        for p in range(10):
            conf[t, p] = int(((pred == p) & m).sum())

    print()
    print("confusion matrix (rows = true label, cols = predicted):")
    print("       " + "".join("%7d" % d for d in range(10)))
    for d in range(10):
        print("  %d    " % d + "".join("%7d" % conf[d, c] for c in range(10)))

    top2 = np.argsort(-logits, axis=1)[:, :2]
    in_top2 = sum(1 for i in range(N) if true[i] in top2[i])
    print()
    print("top-2 accuracy: %d/%d = %.2f%%" % (in_top2, N, 100.0 * in_top2 / N))

    print()
    if acc >= 90.0:
        print("VERDICT: recognises digits reliably (>=90%% on 10000 unseen images).")
    elif acc >= 70.0:
        print("VERDICT: works, but weak (%.1f%%). Only clean, well-centred "
              "digits are safe." % acc)
    else:
        print("VERDICT: does NOT recognise digits reliably (%.1f%%)." % acc)
    return 0


if __name__ == "__main__":
    sys.exit(main())
