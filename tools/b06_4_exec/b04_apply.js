const TARGET='8b2be0a7c5d0d05d';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(!doc||doc.uuid!==TARGET) return JSON.stringify({__error:'ABORT: wrong document '+(doc&&doc.uuid)});
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {}; for(const c of comps) byDes[c.getState_Designator()] = c;
const batch = [{"des": "R6030", "x": 3575.0, "y": -758.0, "rot": 90, "layer": 2}, {"des": "R6031", "x": 3540.0, "y": -758.0, "rot": 90, "layer": 2}, {"des": "R6032", "x": 3575.0, "y": -2954.0, "rot": 90, "layer": 2}, {"des": "R6033", "x": 3540.0, "y": -2954.0, "rot": 90, "layer": 2}, {"des": "R6034", "x": 3575.0, "y": -1368.0, "rot": 90, "layer": 2}, {"des": "R6035", "x": 3540.0, "y": -1368.0, "rot": 90, "layer": 2}, {"des": "RP1", "x": 3575.0, "y": -3146.0, "rot": 90, "layer": 2}, {"des": "U15012", "x": 450.0, "y": -380.0, "rot": 90, "layer": 1}, {"des": "U8007", "x": 1265.04, "y": -440.0, "rot": 90, "layer": 1}, {"des": "U8008", "x": 1667.69, "y": -590.0, "rot": 90, "layer": 1}, {"des": "U8009", "x": 1265.04, "y": -1222.0, "rot": 90, "layer": 1}, {"des": "U8010", "x": 1667.69, "y": -2254.0, "rot": 90, "layer": 1}, {"des": "U8011", "x": 1265.04, "y": -2004.0, "rot": 90, "layer": 1}, {"des": "U8016", "x": 2085.25, "y": -380.0, "rot": 90, "layer": 1}, {"des": "U8017", "x": 2085.25, "y": -1744.0, "rot": 90, "layer": 1}, {"des": "U8018", "x": 2085.25, "y": -2426.0, "rot": 90, "layer": 1}, {"des": "U8019", "x": 2085.25, "y": -1062.0, "rot": 90, "layer": 1}, {"des": "U8020", "x": 2512.68, "y": -1784.0, "rot": 90, "layer": 1}, {"des": "U8132", "x": 3077.98, "y": -740.0, "rot": 90, "layer": 1}, {"des": "U8133", "x": 3077.98, "y": -2122.0, "rot": 90, "layer": 1}, {"des": "U8134", "x": 864.99, "y": -540.0, "rot": 90, "layer": 1}, {"des": "U8135", "x": 864.99, "y": -1522.0, "rot": 90, "layer": 1}, {"des": "U8136", "x": 864.99, "y": -2504.0, "rot": 90, "layer": 1}, {"des": "U8137", "x": 450.0, "y": -1894.0, "rot": 90, "layer": 1}, {"des": "U8138", "x": 450.0, "y": -1112.0, "rot": 90, "layer": 1}];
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
