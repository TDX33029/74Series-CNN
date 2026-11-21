#!/usr/bin/env python3
"""泛化版应用脚本：同时设置 X+Y(可选 rot/layer)，支持换列。

用法: python tools/layout_tools/apply_xy.py <uuid> <layout.json> <result.json>
layout.json 格式: {"<des>":{"x":..,"y":..,"rot":..,"layer":..}, ...}
"""
import json,sys,os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bridge_run import run

def main():
    uuid=sys.argv[1];layout=json.load(open(sys.argv[2],encoding='utf-8'));outf=sys.argv[3]
    coords=', '.join(
        f"'{k}':[{v['x']},{v['y']},{v.get('rot',90)},{v.get('layer',1)}]"
        for k,v in sorted(layout.items()))
    js=f"""
const TARGET='{uuid}';
const doc=await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(!doc||doc.uuid!==TARGET) return JSON.stringify({{__error:'ABORT wrong doc',cur:(doc&&doc.uuid)||null}});
const NEW={{{coords}}};
const comps=await eda.pcb_PrimitiveComponent.getAll();
const by=Object.fromEntries(comps.map(c=>[c.getState_Designator(),c]));
const applied=[];const missing=[];
for(const [des,p] of Object.entries(NEW)){{
  const c=by[des];
  if(!c){{missing.push(des);continue;}}
  const a=c.toAsync();
  a.setState_X(p[0]); a.setState_Y(p[1]); a.setState_Rotation(p[2]);
  if(p[3]!==a.getState_Layer()) a.setState_Layer(p[3]);
  await a.done();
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
    res,err=run(js,timeout=180)
    if err:print('ERROR:',err);sys.exit(1)
    open(outf,'w',encoding='utf-8').write(res)
    d=json.loads(res)
    print(f"applied={d.get('applied')} missing={d.get('missing')} saved={d.get('saved')}")
    if d.get('__error') or d.get('missing') or not d.get('saved'):sys.exit(2)
    # 回读一致性硬校验：实际坐标与目标坐标不符(>0.5mil)即 FAIL，防止写错 X/Y 而静默通过
    bad=[v for v in d.get('verify',[])
         if v.get('ax') is None or v.get('ay') is None
         or abs(v['ax']-v['tx'])>0.5 or abs(v['ay']-v['ty'])>0.5]
    if bad:
        print('READBACK MISMATCH:',bad[:20]);sys.exit(3)

if __name__=='__main__':main()
