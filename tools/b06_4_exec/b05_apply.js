const TARGET='8b2be0a7c5d0d05d';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(!doc||doc.uuid!==TARGET) return JSON.stringify({__error:'ABORT: wrong document '+(doc&&doc.uuid)});
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {}; for(const c of comps) byDes[c.getState_Designator()] = c;
const batch = [{"des": "U8139", "x": 450.0, "y": -2626.0, "rot": 90, "layer": 1}, {"des": "U8140", "x": 1900.0, "y": -2980.0, "rot": 0, "layer": 1}, {"des": "U8141", "x": 1265.04, "y": -2786.0, "rot": 90, "layer": 1}, {"des": "U8142", "x": 1667.69, "y": -1422.0, "rot": 90, "layer": 1}, {"des": "U8143", "x": 2512.68, "y": -420.0, "rot": 90, "layer": 1}, {"des": "U8148", "x": 2512.68, "y": -2616.0, "rot": 90, "layer": 1}, {"des": "U8155", "x": 2512.68, "y": -1102.0, "rot": 90, "layer": 1}];
const results=[];
for(const b of batch){
  const a = byDes[b.des] ? byDes[b.des].toAsync() : null;
  if(!a){ results.push({des:b.des, err:'NOT_FOUND'}); continue; }
  try{
    a.setState_X(b.x); a.setState_Y(b.y);
    a.setState_Rotation(b.rot);
    if(b.layer !== a.getState_Layer()) a.setState_Layer(b.layer);
    await a.done();
    results.push({des:b.des, x:a.getState_X(), y:a.getState_Y(), rot:a.getState_Rotation(), layer:a.getState_Layer()});
  }catch(e){ results.push({des:b.des, err:String(e).slice(0,80)}); }
}
return JSON.stringify({n:results.length, results:results});
