import json, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(__file__))
import br

AUTH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".work", "auth"))
PROJ = "f915e75a7ef6476a9362d994bfcd2727"
data = json.load(open(os.path.join(AUTH, "split_projects.json"), encoding="utf-8"))["B04R_CONV1"]["boards"]

def run_cli(args):
    p = subprocess.run(["easyeda"] + args, capture_output=True, text=True, timeout=120)
    return p.returncode, (p.stdout or "") + (p.stderr or "")

for key, rec in data.items():
    pcb, sch = rec["p"], rec["s"]
    rc, out = run_cli(["doc", "open", pcb, "--project", PROJ])
    if rc != 0:
        print(key, "OPEN_FAIL", out[-300:])
        continue
    code = """
var pr = await eda.dmt_Pcb.modifyPcbName("%s", "%s-PCB");
var sr = await eda.dmt_Schematic.modifySchematicName("%s", "%s-SCH");
var pi = await eda.dmt_Pcb.getPcbInfo("%s");
var si = await eda.dmt_Schematic.getSchematicInfo("%s");
return {pcb:pr, sch:sr, pcbName:pi&&pi.name, schName:si&&si.name};
""" % (pcb, key, sch, key, pcb, sch)
    try:
        r = br.ex(code, attempts=2, timeout=180)
        print(key, json.dumps(r, ensure_ascii=False))
    except Exception as e:
        print(key, "BR_FAIL", repr(e)[:500])
    time.sleep(0.5)
