const TARGET='3faffcdc699b4571';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(!doc||doc.uuid!==TARGET) return JSON.stringify({__error:'ABORT: wrong document '+(doc&&doc.uuid)});
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {}; for(const c of comps) byDes[c.getState_Designator()] = c;
const batch = [{"des": "R31078", "x": 3390.0, "y": -1048.0, "rot": 90, "layer": 2}, {"des": "Q21040", "x": 3565.0, "y": -926.0, "rot": 90, "layer": 2}, {"des": "R31079", "x": 3480.0, "y": -926.0, "rot": 90, "layer": 2}, {"des": "R31080", "x": 3390.0, "y": -926.0, "rot": 90, "layer": 2}, {"des": "Q21041", "x": 3565.0, "y": -804.0, "rot": 90, "layer": 2}, {"des": "R31081", "x": 3480.0, "y": -804.0, "rot": 90, "layer": 2}, {"des": "R31082", "x": 3390.0, "y": -804.0, "rot": 90, "layer": 2}, {"des": "Q21042", "x": 3565.0, "y": -682.0, "rot": 90, "layer": 2}, {"des": "R31083", "x": 3480.0, "y": -682.0, "rot": 90, "layer": 2}, {"des": "R31084", "x": 3390.0, "y": -682.0, "rot": 90, "layer": 2}, {"des": "Q21043", "x": 3565.0, "y": -560.0, "rot": 90, "layer": 2}, {"des": "R31085", "x": 3480.0, "y": -560.0, "rot": 90, "layer": 2}, {"des": "R31086", "x": 3390.0, "y": -560.0, "rot": 90, "layer": 2}];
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
