const TARGET='3faffcdc699b4571';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(!doc||doc.uuid!==TARGET) return JSON.stringify({__error:'ABORT: wrong document '+(doc&&doc.uuid)});
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {}; for(const c of comps) byDes[c.getState_Designator()] = c;
const batch = [{"des": "LED_RQ_HIGH_L0_5", "x": 3845.5, "y": -682.0, "rot": 0, "layer": 1}, {"des": "LED_RQ_HIGH_L0_6", "x": 3845.5, "y": -560.0, "rot": 0, "layer": 1}, {"des": "RP1", "x": 3480.0, "y": -3140.0, "rot": 90, "layer": 2}, {"des": "Q21026", "x": 3565.0, "y": -2948.0, "rot": 90, "layer": 2}, {"des": "R31051", "x": 3480.0, "y": -2948.0, "rot": 90, "layer": 2}, {"des": "R31052", "x": 3390.0, "y": -2948.0, "rot": 90, "layer": 2}, {"des": "Q21027", "x": 3565.0, "y": -2826.0, "rot": 90, "layer": 2}, {"des": "R31053", "x": 3480.0, "y": -2826.0, "rot": 90, "layer": 2}, {"des": "R31054", "x": 3390.0, "y": -2826.0, "rot": 90, "layer": 2}, {"des": "Q21028", "x": 3565.0, "y": -2704.0, "rot": 90, "layer": 2}, {"des": "R31055", "x": 3480.0, "y": -2704.0, "rot": 90, "layer": 2}, {"des": "R31056", "x": 3390.0, "y": -2704.0, "rot": 90, "layer": 2}, {"des": "Q21029", "x": 3565.0, "y": -2582.0, "rot": 90, "layer": 2}, {"des": "R31057", "x": 3480.0, "y": -2582.0, "rot": 90, "layer": 2}, {"des": "R31058", "x": 3390.0, "y": -2582.0, "rot": 90, "layer": 2}, {"des": "Q21031", "x": 3565.0, "y": -2460.0, "rot": 90, "layer": 2}, {"des": "R31061", "x": 3480.0, "y": -2460.0, "rot": 90, "layer": 2}, {"des": "R31062", "x": 3390.0, "y": -2460.0, "rot": 90, "layer": 2}, {"des": "Q21032", "x": 3565.0, "y": -2338.0, "rot": 90, "layer": 2}, {"des": "R31063", "x": 3480.0, "y": -2338.0, "rot": 90, "layer": 2}, {"des": "R31064", "x": 3390.0, "y": -2338.0, "rot": 90, "layer": 2}, {"des": "Q21034", "x": 3565.0, "y": -2216.0, "rot": 90, "layer": 2}, {"des": "R31067", "x": 3480.0, "y": -2216.0, "rot": 90, "layer": 2}, {"des": "R31068", "x": 3390.0, "y": -2216.0, "rot": 90, "layer": 2}, {"des": "Q21035", "x": 3565.0, "y": -2094.0, "rot": 90, "layer": 2}];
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
