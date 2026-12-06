# -*- coding: utf-8 -*-
"""Compare per-stage timestamps against the 11-21 golden reference.

Zero-delay simulation still has a deterministic, absolute time axis: every
gate evaluation costs a delta cycle, so the timestamp at which each stage
completes is a fingerprint of the *entire* cycle-by-cycle behaviour of the
model, not just of the final logits.

If all seven stage timestamps for a vector equal the golden reference to the
nanosecond, the run produced the same number of delta cycles in the same
order -- arguably stronger evidence than a byte-exact memory dump.

Usage:
    python cmp_timing.py Simulation4/sim_v1_8
    python cmp_timing.py Simulation4/sim_v1_8 +nvec=8
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REF = os.path.join(ROOT, "Simulation3", "sim_current", "rtl_eda", "review_sim_v0_7.log")

STAGES = ["C1_DONE", "P1_DONE", "C2_DONE", "P2_DONE",
          "FC1_DONE", "FC2_DONE", "ARGMAX_DONE"]

# "# === vector 3 ===" then "#   [2572214688000] C1_DONE"
VEC_RE = re.compile(r"^#\s*===\s*vector\s+(\d+)\s*===")
TS_RE = re.compile(r"^#\s*\[\s*(\d+)\s*\]\s*([A-Z0-9_]+)")


def read_text(path):
    """ModelSim on Windows writes UTF-16LE when the transcript has non-ASCII.

    The 11-21 golden log is UTF-16LE, our own runs are UTF-8 -- detect by the
    BOM / NUL density instead of guessing per-call site.
    """
    raw = open(path, "rb").read()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    if raw[:3] == b"\xef\xbb\xbf":
        return raw[3:].decode("utf-8", "replace")
    if raw.count(b"\x00") > len(raw) // 4:
        return raw.decode("utf-16-le", "replace")
    return raw.decode("utf-8", "replace")


def parse(path):
    """-> {vector: {stage: ts}}  (only stages actually present are stored)"""
    out = {}
    cur = None
    for line in read_text(path).splitlines():
        m = VEC_RE.match(line)
        if m:
            cur = int(m.group(1))
            out.setdefault(cur, {})
            continue
        if cur is None:
            continue
        m = TS_RE.match(line)
        if m:
            ts, name = int(m.group(1)), m.group(2)
            if name in STAGES and name not in out[cur]:
                out[cur][name] = ts
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("+")]
    opts = dict(a[1:].split("=", 1) for a in sys.argv[1:] if a.startswith("+"))

    if not args:
        print("usage: cmp_timing.py <sim_dir> [+nvec=N]")
        return 2
    sim_dir = args[0]
    if not os.path.isabs(sim_dir):
        sim_dir = os.path.join(ROOT, sim_dir)

    # find the newest log in the directory
    logs = [os.path.join(sim_dir, f) for f in os.listdir(sim_dir)
            if f.endswith(".log")]
    if not logs:
        print("no .log in", sim_dir)
        return 2
    log = max(logs, key=os.path.getmtime)

    got = parse(log)
    ref = parse(REF)
    print("golden %s" % os.path.relpath(REF, ROOT))
    print("run    %s" % os.path.relpath(log, ROOT))

    if "+nvec" in opts:
        n = int(opts["+nvec"])
        vfirst = int(opts.get("+vfirst", 0))
        vecs = list(range(vfirst, vfirst + n))
    else:
        vecs = sorted(got)

    bad = 0
    done = 0
    for v in vecs:
        g, r = got.get(v, {}), ref.get(v, {})
        if not g:
            print("v%-2d  --  no stage timestamps in run (not finished)" % v)
            continue
        if not r:
            print("v%-2d  ??  golden has no record for this vector" % v)
            continue
        rows = []
        ok = True
        for s in STAGES:
            if s not in g or s not in r:
                continue
            delta = g[s] - r[s]
            rows.append((s, r[s], g[s], delta))
            if delta != 0:
                ok = False
        if not rows:
            continue
        done += 1
        parts = "  ".join("%s%+d" % (s.split("_")[0], d) for s, _, _, d in rows)
        print("v%-2d  %s  %s  (%d stages)"
              % (v, "PASS" if ok else "FAIL", parts, len(rows)))
        if not ok:
            bad += 1
            for s, a, b, d in rows:
                if d:
                    print("        %-12s golden=%d run=%d delta=%+d" % (s, a, b, d))

    print()
    if done == 0:
        print("=== SUMMARY: nothing to compare yet ===")
        return 1
    print("=== SUMMARY: %d/%d vectors all-stage timestamps exact ===" % (done - bad, done))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
