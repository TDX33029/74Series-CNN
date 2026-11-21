const TARGET='8f37d401e8303546';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(!doc||doc.uuid!==TARGET) return JSON.stringify({__error:'ABORT: wrong document '+(doc&&doc.uuid)});
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {}; for(const c of comps) byDes[c.getState_Designator()] = c;
const batch = [{"des": "R31104", "x": 3640.0, "y": -932.0, "rot": 90, "layer": 2}, {"des": "R31107", "x": 3400.0, "y": -810.0, "rot": 90, "layer": 2}, {"des": "Q21055", "x": 3520.0, "y": -810.0, "rot": 0, "layer": 2}, {"des": "R31106", "x": 3640.0, "y": -810.0, "rot": 90, "layer": 2}, {"des": "R31109", "x": 3400.0, "y": -688.0, "rot": 90, "layer": 2}, {"des": "Q21056", "x": 3520.0, "y": -688.0, "rot": 0, "layer": 2}, {"des": "R31108", "x": 3640.0, "y": -688.0, "rot": 90, "layer": 2}, {"des": "R31111", "x": 3400.0, "y": -566.0, "rot": 90, "layer": 2}, {"des": "Q21057", "x": 3520.0, "y": -566.0, "rot": 0, "layer": 2}, {"des": "R31110", "x": 3640.0, "y": -566.0, "rot": 90, "layer": 2}];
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
