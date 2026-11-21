const TARGET='8f37d401e8303546';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(!doc||doc.uuid!==TARGET) return JSON.stringify({__error:'ABORT: wrong document '+(doc&&doc.uuid)});
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {}; for(const c of comps) byDes[c.getState_Designator()] = c;
const batch = [{"des": "R31060", "x": 3400.0, "y": -2954.0, "rot": 90, "layer": 2}, {"des": "Q21030", "x": 3520.0, "y": -2954.0, "rot": 0, "layer": 2}, {"des": "R31059", "x": 3640.0, "y": -2954.0, "rot": 90, "layer": 2}, {"des": "R31066", "x": 3400.0, "y": -2832.0, "rot": 90, "layer": 2}, {"des": "Q21033", "x": 3520.0, "y": -2832.0, "rot": 0, "layer": 2}, {"des": "R31065", "x": 3640.0, "y": -2832.0, "rot": 90, "layer": 2}, {"des": "R31080", "x": 3400.0, "y": -2710.0, "rot": 90, "layer": 2}, {"des": "Q21040", "x": 3520.0, "y": -2710.0, "rot": 0, "layer": 2}, {"des": "R31079", "x": 3640.0, "y": -2710.0, "rot": 90, "layer": 2}, {"des": "R31097", "x": 3400.0, "y": -2588.0, "rot": 90, "layer": 2}, {"des": "Q21050", "x": 3520.0, "y": -2588.0, "rot": 0, "layer": 2}, {"des": "R31096", "x": 3640.0, "y": -2588.0, "rot": 90, "layer": 2}, {"des": "R1", "x": 3400.0, "y": -2466.0, "rot": 90, "layer": 2}, {"des": "Q21041", "x": 3520.0, "y": -2466.0, "rot": 0, "layer": 2}, {"des": "R31081", "x": 3640.0, "y": -2466.0, "rot": 90, "layer": 2}, {"des": "R31089", "x": 3400.0, "y": -2344.0, "rot": 90, "layer": 2}, {"des": "Q21046", "x": 3520.0, "y": -2344.0, "rot": 0, "layer": 2}, {"des": "R31088", "x": 3640.0, "y": -2344.0, "rot": 90, "layer": 2}, {"des": "R2", "x": 3400.0, "y": -2222.0, "rot": 90, "layer": 2}, {"des": "Q21042", "x": 3520.0, "y": -2222.0, "rot": 0, "layer": 2}, {"des": "R31082", "x": 3640.0, "y": -2222.0, "rot": 90, "layer": 2}, {"des": "R31091", "x": 3400.0, "y": -2100.0, "rot": 90, "layer": 2}, {"des": "Q21047", "x": 3520.0, "y": -2100.0, "rot": 0, "layer": 2}, {"des": "R31090", "x": 3640.0, "y": -2100.0, "rot": 90, "layer": 2}, {"des": "R31093", "x": 3400.0, "y": -1978.0, "rot": 90, "layer": 2}];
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
