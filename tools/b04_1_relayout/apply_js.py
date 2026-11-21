#!/usr/bin/env python3
"""生成应用新 y 坐标的 JS：校验文档->逐片 setState_Y->保存->回读。"""
import json,sys
layout=json.load(open(sys.argv[1],encoding='utf-8'))
# 内嵌坐标字典
coords=', '.join(f"'{k}':{v['y']}" for k,v in sorted(layout.items()))
js=f"""
const TARGET='57b3a17d097a9dc8';
const doc=await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(!doc||doc.uuid!==TARGET) return JSON.stringify({{__error:'ABORT wrong doc',cur:(doc&&doc.uuid)||null}});
const NEWY={{{coords}}};
const comps=await eda.pcb_PrimitiveComponent.getAll();
const by=Object.fromEntries(comps.map(c=>[c.getState_Designator(),c]));
const applied=[];const missing=[];
for(const [des,ny] of Object.entries(NEWY)){{
  const c=by[des];
  if(!c){{missing.push(des);continue;}}
  const a=c.toAsync(); a.setState_Y(ny); await a.done();
  applied.push(des);
}}
// 保存
let saved=false;let saveErr=null;
try{{ saved=await eda.pcb_Document.save(); }}catch(e){{ saveErr=String(e); }}
// 回读验证
const check=await eda.pcb_PrimitiveComponent.getAll();
const rb=Object.fromEntries(check.map(c=>[c.getState_Designator(),c]));
const verify=[];
for(const [des,ny] of Object.entries(NEWY)){{
  const c=rb[des];
  verify.push({{des, target:ny, actual:c?Math.round(c.getState_Y()*100)/100:null}});
}}
return JSON.stringify({{applied:applied.length, missing, saved, saveErr, verify}});
"""
open(sys.argv[2],'w',encoding='utf-8').write(js)
print('wrote',sys.argv[2])
