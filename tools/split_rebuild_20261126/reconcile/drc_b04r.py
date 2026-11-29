#!/usr/bin/env python3
"""按 B04R 窗口跑真实 DRC（绝不落到 BM1746N1）。"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import br

UUID = sys.argv[1]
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
    for(const it of (s.list||[]).slice(0,30)){
      detail.push({cat:cat.name, sub:s.name, o1:it.obj1Suffix, o2:it.obj2Suffix, d:(it.errData&&it.errData.minDistance)});
    }
  }
}
return {cats: cats, detail: detail};
""" % UUID

env = dict(os.environ, MSYS_NO_PATHCONV="1")
r = subprocess.run(["easyeda", "doc", "switch", UUID,
                    "--project", "f915e75a7ef6476a9362d994bfcd2727",
                    "--window", os.environ.get("EDA_WINDOW_ID", "")],
                   capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
                   timeout=120)
print("switch:", (r.stdout or r.stderr or "").strip()[-120:])
try:
    d = br.ex(JS, attempts=2, timeout=900)
except Exception as e:
    print("DRC FAIL", e)
    sys.exit(2)
print(json.dumps(d, ensure_ascii=False, indent=1)[:4000])
