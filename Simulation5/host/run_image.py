# -*- coding: utf-8 -*-
"""Run ONE image through the 72-board netlist and report the B10 decision.

This is the "demo" entry point.  It does what run_image.bat does but in Python,
where path handling and quoting are predictable.

    python run_image.py mydigit.png --label 7
    python run_image.py photo.jpg  --label 3 --invert
    python run_image.py --vector 0          # replay an existing MNIST vector

The heavy part is the netlist simulation: ~5-6 minutes for one image, because
the 8 MHz board oscillator has to clock 902 real devices through seven stages.
"""
from __future__ import annotations

import argparse
import glob
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))          # .../74Series-CNN
SIM5 = os.path.join(ROOT, "Simulation5")
PROJ = os.path.join(SIM5, "projects", "joint")
RUN = os.path.join(PROJ, "run_v0")
LIB = os.path.join(PROJ, "work2020")
WORK = os.path.join(ROOT, ".work_image")
VEC = os.path.join(WORK, "vectors")

MS = r"C:\Program Files\Modelsim\win64"
VSIM = os.path.join(MS, "vsim.exe")

sys.path.insert(0, HERE)
import make_input as M


def win(p):
    """ModelSim is a native Windows binary: it needs D:/... not /d/... ."""
    return os.path.abspath(p).replace("\\", "/")


def stage(img_hex):
    """Put the weights and reference data where the testbench expects them.

    IMPORTANT: never copy vectors/img_0.hex here.  That file IS the image under
    test -- overwriting it with the stock vector 0 makes every image classify
    as the digit 0 (this bug cost one debug cycle).
    """
    os.makedirs(VEC, exist_ok=True)
    src = os.path.join(ROOT, "weights", "x28s")
    for f in glob.glob(os.path.join(src, "*.hex")):
        shutil.copy2(f, WORK)
    for f in glob.glob(os.path.join(src, "vectors", "*.hex")):
        if os.path.basename(f) == "img_0.hex":
            continue                      # keep the caller's image
        shutil.copy2(f, VEC)
    # a brand-new image has no golden reference -- remove vector 0's, otherwise
    # the testbench compares against the wrong answer and reports FAIL
    for stale in ("logit_0.hex", "exp_c1_0.hex", "exp_p1_0.hex",
                  "exp_c2_0.hex", "exp_p2_0.hex", "exp_fc1_0.hex"):
        p = os.path.join(VEC, stale)
        if os.path.exists(p):
            os.remove(p)


def run(gui=False, env_extra=None):
    if not os.path.exists(VSIM):
        raise SystemExit("ModelSim 2020.4 not found at %s" % VSIM)
    if not os.path.isdir(LIB):
        raise SystemExit(
            "compiled library missing: %s\n"
            "build it once with:\n"
            "  cd %s\n"
            "  vlib work2020\n"
            "  vlog -work work2020 -sv \"%s\" \"%s\" \"%s\""
            % (LIB, PROJ,
               os.path.join(ROOT, "Simulation4/rtl_eda/models_eda.v"),
               os.path.join(ROOT, "Simulation4/rtl_eda/cnn74_top_eda.v"),
               os.path.join(ROOT, "Simulation4/rtl_eda/tb_numeric_current.v")))

    env = dict(os.environ)
    env["PATH"] = MS + os.pathsep + env.get("PATH", "")
    env["MGLS_LICENSE_FILE"] = os.path.join(MS, "LICENSE.TXT")
    # wave_demo.do reads WBASE so the GUI always loads the image under test
    env["WBASE"] = win(WORK)
    if env_extra:
        env.update(env_extra)

    log = os.path.join(RUN, "sim_image.log")
    if os.path.exists(log):
        os.remove(log)

    if gui:
        # Open the ModelSim GUI.  The do-file already issues its own "vsim"
        # command (with +acc and the wave list), so this invocation must NOT
        # name tb_numeric or pass -voptargs -- doing both makes vsim load the
        # design twice and it dies with a SIGSEGV stack trace (2026-12-11).
        do = os.path.join(PROJ, "wave_demo.do")
        cmd = [VSIM, "-gui", "-do", "do \"%s\"" % win(do)]
        print("running (GUI): %s" % " ".join(cmd))
        print("(ModelSim opens, runs ~30 s, then stops at the decision window)")
        print("(close the ModelSim window when you are done)")
        t0 = time.time()
        proc = subprocess.Popen(cmd, cwd=RUN, env=env)
        rc = proc.wait()
        dt = time.time() - t0
        print("vsim rc=%d in %.0f s" % (rc, dt))
        # In GUI mode the transcript lives in the ModelSim window, not in our
        # pipe.  Read whatever the previous headless run left behind so
        # report() still prints something useful.
        return log, rc

    cmd = [VSIM, "-c", "-do", "run -all; quit -f", "tb_numeric",
           "+nvec=1", "+vfirst=0", "+wbase=%s/" % win(WORK)]
    print("running: %s" % " ".join(cmd))
    print("(this takes 5-6 minutes -- 902 devices, 8 MHz board clock)")
    t0 = time.time()
    with open(log, "wb") as f:
        rc = subprocess.call(cmd, cwd=RUN, env=env, stdout=f,
                             stderr=subprocess.STDOUT)
    dt = time.time() - t0
    print("vsim rc=%d in %.0f s" % (rc, dt))
    return log, rc


def report(log):
    keys = ("argmax_exp=", "VECTOR 0:", "NUMERIC RESULT", "TB RESULT",
            "B10 RESULT port", "B10 hardware argmax")
    hits = []
    # GUI mode does not write this log -- the transcript is in the ModelSim
    # window.  Returning None keeps the caller quiet instead of crashing.
    if not os.path.exists(log):
        print("(no log file: GUI mode leaves the transcript in ModelSim)")
        return None
    with open(log, "r", encoding="utf-8", errors="replace") as f:
        for ln in f:
            if any(k in ln for k in keys):
                hits.append(ln.rstrip().lstrip("# ").strip())
    if not hits:
        print("!! no result lines in the log -- first 20 lines:")
        with open(log, "r", encoding="utf-8", errors="replace") as f:
            for i, ln in enumerate(f):
                if i >= 20:
                    break
                print("   " + ln.rstrip())
        return None
    print("-" * 62)
    for h in hits:
        print(h)
    print("-" * 62)
    return hits


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("image", nargs="?", help="image file to classify")
    ap.add_argument("--label", type=int, default=None, help="ground-truth digit")
    ap.add_argument("--invert", dest="invert", action="store_true", default=True,
                    help="source is dark ink on white paper (DEFAULT)")
    ap.add_argument("--no-invert", dest="invert", action="store_false",
                    help="source is already light ink on a dark background")
    ap.add_argument("--auto-invert", dest="invert", action="store_const",
                    const=None,
                    help="probe the image border and pick the polarity")
    ap.add_argument("--vector", type=int, default=None,
                    help="replay an existing MNIST vector N instead of a file")
    ap.add_argument("--no-run", action="store_true",
                    help="convert only, do not start the simulation")
    ap.add_argument("--gui", action="store_true",
                    help="open the ModelSim GUI with waveforms instead of "
                         "running headless (slower to close, but you can poke "
                         "at signals)")
    ap.add_argument("--render", action="store_true",
                    help="also render the 7-layer PNG when the run finishes")
    ap.add_argument("--preview", dest="preview", action="store_true", default=True,
                    help="write the labelled 28x28 PNG (default: on)")
    ap.add_argument("--no-preview", dest="preview", action="store_false",
                    help="skip the 28x28 PNG")
    a = ap.parse_args()

    if a.vector is not None:
        src = os.path.join(ROOT, "weights", "x28s", "vectors",
                           "img_%d.hex" % a.vector)
        if not os.path.exists(src):
            raise SystemExit("no such vector: %s" % src)
        img = M.read_hex(src)
        print("=== existing vector %d ===" % a.vector)
    elif a.image:
        if not os.path.exists(a.image):
            raise SystemExit("no such image: %s" % a.image)
        info = {}
        img = M.load_image(a.image, invert=a.invert, info=info)
        # Say out loud which polarity was chosen.  Getting this backwards turns
        # white paper into a solid block of "ink" and the netlist then answers
        # confidently and wrongly (2026-12-11: a hand-drawn 2 came back as 8).
        print("polarity: %s -> %s"
              % ({"default": "default, white paper / black ink",
                  "forced": "forced, dark background",
                  "auto": "auto (border median %.0f)" % info["rim_median"]}[
                     info["polarity_how"]],
                 "INVERTED" if info["inverted"] else "as-is"))
    else:
        ap.error("give an image file or --vector N")

    os.makedirs(VEC, exist_ok=True)
    tmp_hex = os.path.join(VEC, "img_0.hex")
    M.write_hex(img, tmp_hex)
    if a.label is not None:
        M.write_meta(os.path.join(VEC, "meta_0.txt"), 0, a.label)
    print("\nwrote %s  (nonzero %d/%d)" % (tmp_hex, int((img > 0).sum()), M.NPIX))

    if int((img > 0).sum()) == 0:
        print("\n!! WARNING: no ink in the image -- every byte is 0.")
        print("   The netlist will run but the answer is meaningless.")
        print("   Check the polarity line above; the other way round is %s."
              % ("--no-invert" if a.invert else "--invert"))
        if not a.no_run:
            print("   Refusing to spend a 30 s run on an empty image.")
            return 3

    if a.preview:
        # Draw the exact bytes that are about to be simulated, so a wrong
        # polarity or a bad crop is visible before waiting 30 s for the run.
        try:
            stem = os.path.splitext(os.path.basename(a.image or "vector"))[0]
            out = os.path.join(HERE, "out", "%s_28x28.png" % stem)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            cmd = [sys.executable, os.path.join(HERE, "render_input.py"),
                   "--hex", tmp_hex, "--out", out]
            if a.image:
                cmd += ["--compare", "--source-for-compare", a.image]
            subprocess.call(cmd)
        except Exception as e:
            print("preview failed: %s" % e)

    if a.no_run:
        print("--no-run: stopping before the simulation")
        return 0

    stage(tmp_hex)
    log, rc = run(gui=a.gui)

    if a.gui:
        # The transcript is in the ModelSim window; there is nothing to parse.
        # The caller reads RESULT3..0 off the waveform / transcript there.
        print("\nGUI run finished (rc=%d)." % rc)
        print("In the ModelSim transcript look for:")
        print("   vector 0: argmax_sw=<n> argmax_hw=<n> (RESULT=<bits>)")
        print("   BUS MONITOR SUMMARY ... VERDICT: CLEAN")
        return 0 if rc == 0 else 2

    hits = report(log)

    if a.render and hits:
        try:
            subprocess.call([sys.executable,
                             os.path.join(HERE, "render_layers.py"),
                             "--run", PROJ, "--vec", "0",
                             "--out", os.path.join(HERE, "out", "layers_new.png")])
        except Exception as e:
            print("render failed: %s" % e)

    if not hits:
        return 1
    ok = any("VECTOR 0: PASS" in h or "TB RESULT: PASS" in h for h in hits)
    print("\n%s" % ("RESULT: PASS -- the netlist ran and the B10 decision is valid"
                    if ok else
                    "RESULT: check the log -- either a FAIL or the reference "
                    "vector was removed (expected for a brand-new image)"))
    print("full log: %s" % log)
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
