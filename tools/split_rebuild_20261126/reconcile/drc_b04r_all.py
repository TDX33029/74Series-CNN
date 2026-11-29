#!/usr/bin/env python3
"""B04R 全板真实 DRC（锁定项目窗口）。"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import br

PROJ = "f915e75a7ef6476a9362d994bfcd2727"
JS = r"""
const TARGET = '%s';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.uuid !== TARGET) return {__error:'ABORT: wrong document', current:(doc&&doc.uuid)||null};
const r = await eda.pcb_Drc.check(true, false, true);
const arr = Array.isArray(r) ? r : [];
const cats = arr.map(c=>({name:c.name, n:(c.list||[]).reduce((s,sub)=>s+((sub.list?sub.list.length:0)),0)}));
const detail=[];
for(const cat of arr){
  if(String(cat.name).indexOf('Connection')>=0) continue;
  for(const s of (cat.list||[])){
    for(const it of (s.list||[]).slice(0,20)){
      detail.push({cat:cat.name, sub:s.name, o1:it.obj1Suffix, o2:it.obj2Suffix, d:(it.errData&&it.errData.minDistance)});
    }
  }
}
return {cats: cats, detail: detail};
"""

env = dict(os.environ, MSYS_NO_PATHCONV="1")
proj = json.load(open(os.path.join(os.path.dirname(HERE), ".work", "auth", "split_projects.json"), encoding="utf-8"))
res = {}
for b in range(1, 12):
    rec = proj["B04R_CONV1"]["boards"]["B04R_CONV1-%d" % b]
    u = rec["p"]
    r = subprocess.run(["easyeda", "doc", "switch", u, "--project", PROJ,
                        "--window", os.environ.get("EDA_WINDOW_ID", "")],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
                       timeout=120)
    ok = r.returncode == 0
    try:
        d = br.ex(JS % u, attempts=2, timeout=900)
    except Exception as e:
        d = {"__error": str(e)[:200]}
    res[b] = d
    cats = d.get("cats") if isinstance(d, dict) else None
    print("b%d switch=%s %s" % (b, ok, cats if cats else d), flush=True)
    sys.stdout.flush()

with open(os.path.join(os.path.dirname(HERE), ".work", "auth", "B04R_DRC.json"), "w", encoding="utf-8") as f:
    json.dump(res, f, ensure_ascii=False, indent=1)
print("saved B04R_DRC.json")
