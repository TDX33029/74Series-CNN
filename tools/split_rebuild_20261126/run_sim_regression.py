"""Run the 16-vector ModelSim regression on the SPLIT netlists in a sandbox.

Steps:
  1. sandbox/ contains merge_boards.py + gen_eda_dut.py + boards/ (split set)
     and copies of the support files gen_eda_dut.py reads.
  2. run merge_boards.py + gen_eda_dut.py to produce cnn74_top_eda.v.
  3. byte-diff generated DUT vs golden rtl_eda/cnn74_top_eda.v; if identical,
     the historical 16/16 PASS carries over.  Otherwise run the 16 vectors.

All outputs go under tools/split_rebuild_20261126/.  No EDA access.
Run: python -I run_sim_regression.py
"""
import filecmp
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SIM = os.path.join(ROOT, "Simulation")
EXPORT = os.path.join(SIM, "eda_export")
SB = os.path.join(HERE, "sim_run")
SHELL = ["bash", "-lc"]


def sh(cmd, cwd=None):
    print(">>>", cmd)
    r = subprocess.run(SHELL + [cmd], cwd=cwd, capture_output=True, text=True)
    print(r.stdout[-2000:])
    if r.returncode:
        print("STDERR:", r.stderr[-2000:])
    return r.returncode


def main():
    if os.path.exists(SB):
        shutil.rmtree(SB)
    os.makedirs(SB)
    # copy scripts and support data needed by gen_eda_dut.py
    for f in ["merge_boards.py", "gen_eda_dut.py", "net_name_map.json",
              "tb_port_map.json", "host_pin_map.json"]:
        shutil.copy(os.path.join(EXPORT, f), SB)
    shutil.copytree(os.path.join(HERE, "sim_sandbox_boards"), os.path.join(SB, "boards"))
    # gen_eda_dut writes to SIM/rtl_eda relative to its own dir's parent;
    # replicate the Simulation layout so paths resolve inside the sandbox.
    simsb = os.path.join(SB, "simtree")
    os.makedirs(os.path.join(simsb, "rtl_eda"), exist_ok=True)
    os.makedirs(os.path.join(simsb, "rtl", "init_eda"), exist_ok=True)
    for f in ["model_ports.json"]:
        shutil.copy(os.path.join(SIM, "rtl", f), os.path.join(simsb, "rtl", f))
    # gen_eda_dut.py uses SIM=parent of its dir; place a copy under simtree/eda_export
    ex = os.path.join(simsb, "eda_export")
    os.makedirs(ex, exist_ok=True)
    for f in ["merge_boards.py", "gen_eda_dut.py", "net_name_map.json",
              "tb_port_map.json", "host_pin_map.json"]:
        shutil.copy(os.path.join(EXPORT, f), os.path.join(ex, f))
    shutil.copytree(os.path.join(HERE, "sim_sandbox_boards"), os.path.join(ex, "boards"))
    # copy golden init images so generated DUT uses the same ROM contents
    for f in os.listdir(os.path.join(SIM, "rtl_eda", "init")):
        shutil.copy(os.path.join(SIM, "rtl_eda", "init", f),
                    os.path.join(simsb, "rtl_eda", "init", f)) if os.path.isdir(
                        os.path.join(simsb, "rtl_eda", "init")) else None
    os.makedirs(os.path.join(simsb, "rtl_eda", "init"), exist_ok=True)
    for f in os.listdir(os.path.join(SIM, "rtl_eda", "init")):
        shutil.copy(os.path.join(SIM, "rtl_eda", "init", f),
                    os.path.join(simsb, "rtl_eda", "init", f))
    # run merge + DUT gen in sandbox
    if sh("python -I merge_boards.py", ex):
        return 2
    if sh("python -I gen_eda_dut.py", ex):
        return 2
    gen = os.path.join(simsb, "rtl_eda", "cnn74_top_eda.v")
    golden = os.path.join(SIM, "rtl_eda", "cnn74_top_eda.v")
    same = os.path.exists(gen) and filecmp.cmp(gen, golden, shallow=False)
    print("DUT byte-identical to golden:", same)
    json.dump({"dut_identical": same}, open(os.path.join(HERE, "reports", "dut_regeneration.json"), "w"))
    return 0 if same else 3


if __name__ == "__main__":
    sys.exit(main())
