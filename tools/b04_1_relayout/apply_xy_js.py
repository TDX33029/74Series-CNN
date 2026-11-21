#!/usr/bin/env python3
"""生成同时设置 X 和 Y 的应用脚本（支持换列方案）。"""
import json,sys
layout=json.load(open(sys.argv[1],encoding='utf-8'))
coords=', '.join(f"'{k}':[{v['x']},{v['y']}]" for k,v in sorted(layout.items()))
js=f"""
const TARGET='57b3a17d097a9dc8';
const doc=await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(!doc||doc.uuid!==TARGET) return JSON.stringify({{__error:'ABORT wrong doc',cur:(doc&&doc.uuid)||null}});
const NEW={{{coords}}};
const comps=await eda.pcb_PrimitiveComponent.getAll();
const by=Object.fromEntries(comps.map(c=>[c.getState_Designator(),c]));
const applied=[];const missing=[];
for(const [des,p] of Object.entries(NEW)){{
  const c=by[des];
  if(!c){{missing.push(des);continue;}}
  const a=c.toAsync(); a.setState_X(p[0]); a.setState_Y(p[1]); await a.done();
  applied.push(des);
}}
let saved=false,saveErr=null;
try{{saved=await eda.pcb_Document.save();}}catch(e){{saveErr=String(e);}}
const check=await eda.pcb_PrimitiveComponent.getAll();
const rb=Object.fromEntries(check.map(c=>[c.getState_Designator(),c]));
const verify=[];
for(const [des,p] of Object.entries(NEW)){{
  const c=rb[des];
  verify.push({{des,tx:p[0],ty:p[1],ax:c?Math.round(c.getState_X()*100)/100:null,ay:c?Math.round(c.getState_Y()*100)/100:null}});
}}
return JSON.stringify({{applied:applied.length,missing,saved,saveErr,verify}});
"""
open(sys.argv[2],'w',encoding='utf-8').write(js)
print('wrote',sys.argv[2])
