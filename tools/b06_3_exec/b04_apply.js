const TARGET='3faffcdc699b4571';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(!doc||doc.uuid!==TARGET) return JSON.stringify({__error:'ABORT: wrong document '+(doc&&doc.uuid)});
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {}; for(const c of comps) byDes[c.getState_Designator()] = c;
const batch = [{"des": "R31069", "x": 3480.0, "y": -2094.0, "rot": 90, "layer": 2}, {"des": "R31070", "x": 3390.0, "y": -2094.0, "rot": 90, "layer": 2}, {"des": "Q21036", "x": 3565.0, "y": -1972.0, "rot": 90, "layer": 2}, {"des": "R31071", "x": 3480.0, "y": -1972.0, "rot": 90, "layer": 2}, {"des": "R31072", "x": 3390.0, "y": -1972.0, "rot": 90, "layer": 2}, {"des": "Q6002", "x": 3565.0, "y": -1780.0, "rot": 90, "layer": 2}, {"des": "R6003", "x": 3480.0, "y": -1780.0, "rot": 90, "layer": 2}, {"des": "R6004", "x": 3390.0, "y": -1780.0, "rot": 90, "layer": 2}, {"des": "Q6003", "x": 3565.0, "y": -1658.0, "rot": 90, "layer": 2}, {"des": "R6005", "x": 3480.0, "y": -1658.0, "rot": 90, "layer": 2}, {"des": "R6006", "x": 3390.0, "y": -1658.0, "rot": 90, "layer": 2}, {"des": "Q6004", "x": 3565.0, "y": -1536.0, "rot": 90, "layer": 2}, {"des": "R6007", "x": 3480.0, "y": -1536.0, "rot": 90, "layer": 2}, {"des": "R6008", "x": 3390.0, "y": -1536.0, "rot": 90, "layer": 2}, {"des": "Q21023", "x": 3565.0, "y": -1414.0, "rot": 90, "layer": 2}, {"des": "R31045", "x": 3480.0, "y": -1414.0, "rot": 90, "layer": 2}, {"des": "R31046", "x": 3390.0, "y": -1414.0, "rot": 90, "layer": 2}, {"des": "Q21037", "x": 3565.0, "y": -1292.0, "rot": 90, "layer": 2}, {"des": "R31073", "x": 3480.0, "y": -1292.0, "rot": 90, "layer": 2}, {"des": "R31074", "x": 3390.0, "y": -1292.0, "rot": 90, "layer": 2}, {"des": "Q21038", "x": 3565.0, "y": -1170.0, "rot": 90, "layer": 2}, {"des": "R31075", "x": 3480.0, "y": -1170.0, "rot": 90, "layer": 2}, {"des": "R31076", "x": 3390.0, "y": -1170.0, "rot": 90, "layer": 2}, {"des": "Q21039", "x": 3565.0, "y": -1048.0, "rot": 90, "layer": 2}, {"des": "R31077", "x": 3480.0, "y": -1048.0, "rot": 90, "layer": 2}];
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
