#!/usr/bin/env python3
"""导出单块 PCB 的离线规划数据包（板框+排针+全器件+全部焊盘几何/网络）。

用法: python tools/export_board_data.py <pcbUuid> <out.json>
产出 JSON 结构:
  outline: [{layer, polygon:["R",x,y,w,h,0,0]}]
  comps: [{des,x,y,rot,layer,fp,pins:[{n,x,y,pad,net,rot}]}]   (pad 坐标为绝对 mil)
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bridge_run import run  # noqa: E402

JS = r"""
const TARGET='__UUID__';
try{ await eda.dmt_Project.openProject('86c1d8c59be2462ebb49fab075a5c297'); }catch(e){}
await eda.dmt_EditorControl.openDocument(TARGET);
await new Promise(r=>setTimeout(r,3000));
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(!doc||doc.uuid!==TARGET) return JSON.stringify({__error:'ABORT',current:doc&&doc.uuid});
const out={uuid:TARGET, outline:[], comps:[]};
const pl = await eda.pcb_PrimitivePolyline.getAll();
for(const p of pl){
  let layer=null,poly=null;
  try{layer=p.getState_Layer();}catch(e){}
  try{const s=p.getState_Polygon?p.getState_Polygon():null; poly=s&&s.polygon?s.polygon:null;}catch(e){}
  if(poly) out.outline.push({layer,poly});
}
const comps = await eda.pcb_PrimitiveComponent.getAll();
for(const a of comps){
  let des='',x=0,y=0,rot=0,layer=1,fp='';
  try{des=a.getState_Designator();}catch(e){}
  try{x=a.getState_X();}catch(e){}
  try{y=a.getState_Y();}catch(e){}
  try{rot=a.getState_Rotation();}catch(e){}
  try{layer=a.getState_Layer();}catch(e){}
  try{fp=a.getState_Footprint().name;}catch(e){}
  const pins=[];
  try{
    const ps = await a.toAsync().getAllPins();
    for(const p of ps){
      pins.push({n:p.padNumber, x:Math.round(p.x*100)/100, y:Math.round(p.y*100)/100, pad:p.pad, net:p.net||'', rot:p.rotation});
    }
  }catch(e){ pins.push({__err:String(e)}); }
  out.comps.push({des,x:Math.round(x*100)/100,y:Math.round(y*100)/100,rot,layer,fp,pins});
}
return JSON.stringify(out);
"""

def main():
    uuid, outf = sys.argv[1], sys.argv[2]
    res, err = run(JS.replace('__UUID__', uuid), timeout=300)
    if err:
        print('ERROR:', err); sys.exit(1)
    data = json.loads(res)
    if isinstance(data, dict) and data.get('__error'):
        print('ERROR:', data); sys.exit(2)
    json.dump(data, open(outf, 'w', encoding='utf-8'), ensure_ascii=False)
    n = len(data['comps']); pins = sum(len(c['pins']) for c in data['comps'])
    print(f'OK {outf}: outline={len(data["outline"])} comps={n} pins={pins}')

if __name__ == '__main__':
    main()
