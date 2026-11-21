const TARGET='8b2be0a7c5d0d05d';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(!doc||doc.uuid!==TARGET) return JSON.stringify({__error:'ABORT: wrong document '+(doc&&doc.uuid)});
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {}; for(const c of comps) byDes[c.getState_Designator()] = c;
const batch = [{"des": "Q6005", "x": 3655.0, "y": -1734.0, "rot": 0, "layer": 2}, {"des": "Q6006", "x": 3655.0, "y": -1246.0, "rot": 0, "layer": 2}, {"des": "Q6007", "x": 3655.0, "y": -2832.0, "rot": 0, "layer": 2}, {"des": "Q6008", "x": 3655.0, "y": -2588.0, "rot": 0, "layer": 2}, {"des": "Q6009", "x": 3655.0, "y": -2466.0, "rot": 0, "layer": 2}, {"des": "Q6010", "x": 3655.0, "y": -2344.0, "rot": 0, "layer": 2}, {"des": "Q6011", "x": 3655.0, "y": -2100.0, "rot": 0, "layer": 2}, {"des": "Q6012", "x": 3655.0, "y": -1856.0, "rot": 0, "layer": 2}, {"des": "Q6013", "x": 3655.0, "y": -1612.0, "rot": 0, "layer": 2}, {"des": "Q6014", "x": 3655.0, "y": -1490.0, "rot": 0, "layer": 2}, {"des": "Q6015", "x": 3655.0, "y": -1124.0, "rot": 0, "layer": 2}, {"des": "Q6016", "x": 3655.0, "y": -1002.0, "rot": 0, "layer": 2}, {"des": "Q6017", "x": 3655.0, "y": -880.0, "rot": 0, "layer": 2}, {"des": "Q6018", "x": 3655.0, "y": -758.0, "rot": 0, "layer": 2}, {"des": "Q6019", "x": 3655.0, "y": -2954.0, "rot": 0, "layer": 2}, {"des": "Q6020", "x": 3655.0, "y": -1368.0, "rot": 0, "layer": 2}, {"des": "R1", "x": 3540.0, "y": -2710.0, "rot": 90, "layer": 2}, {"des": "R2", "x": 3540.0, "y": -2222.0, "rot": 90, "layer": 2}, {"des": "R3", "x": 3540.0, "y": -1978.0, "rot": 90, "layer": 2}, {"des": "R4", "x": 3540.0, "y": -1734.0, "rot": 90, "layer": 2}, {"des": "R5", "x": 3540.0, "y": -1246.0, "rot": 90, "layer": 2}, {"des": "R6001", "x": 3575.0, "y": -566.0, "rot": 90, "layer": 2}, {"des": "R6002", "x": 3540.0, "y": -566.0, "rot": 90, "layer": 2}, {"des": "R6003", "x": 3575.0, "y": -2710.0, "rot": 90, "layer": 2}, {"des": "R6004", "x": 3575.0, "y": -2222.0, "rot": 90, "layer": 2}];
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
