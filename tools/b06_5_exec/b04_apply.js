const TARGET='8f37d401e8303546';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(!doc||doc.uuid!==TARGET) return JSON.stringify({__error:'ABORT: wrong document '+(doc&&doc.uuid)});
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {}; for(const c of comps) byDes[c.getState_Designator()] = c;
const batch = [{"des": "Q21048", "x": 3520.0, "y": -1978.0, "rot": 0, "layer": 2}, {"des": "R31092", "x": 3640.0, "y": -1978.0, "rot": 90, "layer": 2}, {"des": "R31087", "x": 3400.0, "y": -1856.0, "rot": 90, "layer": 2}, {"des": "Q21045", "x": 3520.0, "y": -1856.0, "rot": 0, "layer": 2}, {"des": "R31086", "x": 3640.0, "y": -1856.0, "rot": 90, "layer": 2}, {"des": "R31085", "x": 3400.0, "y": -1734.0, "rot": 90, "layer": 2}, {"des": "Q21044", "x": 3520.0, "y": -1734.0, "rot": 0, "layer": 2}, {"des": "R31084", "x": 3640.0, "y": -1734.0, "rot": 90, "layer": 2}, {"des": "R3", "x": 3400.0, "y": -1612.0, "rot": 90, "layer": 2}, {"des": "Q21043", "x": 3520.0, "y": -1612.0, "rot": 0, "layer": 2}, {"des": "R31083", "x": 3640.0, "y": -1612.0, "rot": 90, "layer": 2}, {"des": "R31095", "x": 3400.0, "y": -1490.0, "rot": 90, "layer": 2}, {"des": "Q21049", "x": 3520.0, "y": -1490.0, "rot": 0, "layer": 2}, {"des": "R31094", "x": 3640.0, "y": -1490.0, "rot": 90, "layer": 2}, {"des": "R31099", "x": 3400.0, "y": -1298.0, "rot": 90, "layer": 2}, {"des": "Q21051", "x": 3520.0, "y": -1298.0, "rot": 0, "layer": 2}, {"des": "R31098", "x": 3640.0, "y": -1298.0, "rot": 90, "layer": 2}, {"des": "R31101", "x": 3400.0, "y": -1176.0, "rot": 90, "layer": 2}, {"des": "Q21052", "x": 3520.0, "y": -1176.0, "rot": 0, "layer": 2}, {"des": "R31100", "x": 3640.0, "y": -1176.0, "rot": 90, "layer": 2}, {"des": "R31103", "x": 3400.0, "y": -1054.0, "rot": 90, "layer": 2}, {"des": "Q21053", "x": 3520.0, "y": -1054.0, "rot": 0, "layer": 2}, {"des": "R31102", "x": 3640.0, "y": -1054.0, "rot": 90, "layer": 2}, {"des": "R31105", "x": 3400.0, "y": -932.0, "rot": 90, "layer": 2}, {"des": "Q21054", "x": 3520.0, "y": -932.0, "rot": 0, "layer": 2}];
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
