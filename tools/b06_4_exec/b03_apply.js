const TARGET='8b2be0a7c5d0d05d';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(!doc||doc.uuid!==TARGET) return JSON.stringify({__error:'ABORT: wrong document '+(doc&&doc.uuid)});
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {}; for(const c of comps) byDes[c.getState_Designator()] = c;
const batch = [{"des": "R6005", "x": 3575.0, "y": -1978.0, "rot": 90, "layer": 2}, {"des": "R6006", "x": 3575.0, "y": -1734.0, "rot": 90, "layer": 2}, {"des": "R6007", "x": 3575.0, "y": -1246.0, "rot": 90, "layer": 2}, {"des": "R6008", "x": 3575.0, "y": -2832.0, "rot": 90, "layer": 2}, {"des": "R6009", "x": 3540.0, "y": -2832.0, "rot": 90, "layer": 2}, {"des": "R6010", "x": 3575.0, "y": -2588.0, "rot": 90, "layer": 2}, {"des": "R6011", "x": 3540.0, "y": -2588.0, "rot": 90, "layer": 2}, {"des": "R6012", "x": 3575.0, "y": -2466.0, "rot": 90, "layer": 2}, {"des": "R6013", "x": 3540.0, "y": -2466.0, "rot": 90, "layer": 2}, {"des": "R6014", "x": 3575.0, "y": -2344.0, "rot": 90, "layer": 2}, {"des": "R6015", "x": 3540.0, "y": -2344.0, "rot": 90, "layer": 2}, {"des": "R6016", "x": 3575.0, "y": -2100.0, "rot": 90, "layer": 2}, {"des": "R6017", "x": 3540.0, "y": -2100.0, "rot": 90, "layer": 2}, {"des": "R6018", "x": 3575.0, "y": -1856.0, "rot": 90, "layer": 2}, {"des": "R6019", "x": 3540.0, "y": -1856.0, "rot": 90, "layer": 2}, {"des": "R6020", "x": 3575.0, "y": -1612.0, "rot": 90, "layer": 2}, {"des": "R6021", "x": 3540.0, "y": -1612.0, "rot": 90, "layer": 2}, {"des": "R6022", "x": 3575.0, "y": -1490.0, "rot": 90, "layer": 2}, {"des": "R6023", "x": 3540.0, "y": -1490.0, "rot": 90, "layer": 2}, {"des": "R6024", "x": 3575.0, "y": -1124.0, "rot": 90, "layer": 2}, {"des": "R6025", "x": 3540.0, "y": -1124.0, "rot": 90, "layer": 2}, {"des": "R6026", "x": 3575.0, "y": -1002.0, "rot": 90, "layer": 2}, {"des": "R6027", "x": 3540.0, "y": -1002.0, "rot": 90, "layer": 2}, {"des": "R6028", "x": 3575.0, "y": -880.0, "rot": 90, "layer": 2}, {"des": "R6029", "x": 3540.0, "y": -880.0, "rot": 90, "layer": 2}];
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
