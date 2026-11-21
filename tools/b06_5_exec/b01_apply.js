const TARGET='8f37d401e8303546';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(!doc||doc.uuid!==TARGET) return JSON.stringify({__error:'ABORT: wrong document '+(doc&&doc.uuid)});
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {}; for(const c of comps) byDes[c.getState_Designator()] = c;
const batch = [{"des": "U8001", "x": 381.0, "y": -395.96, "rot": 90, "layer": 1}, {"des": "U8013", "x": 381.0, "y": -1178.0, "rot": 90, "layer": 1}, {"des": "U8014", "x": 381.0, "y": -1960.06, "rot": 90, "layer": 1}, {"des": "U8002", "x": 847.7, "y": -490.1, "rot": 90, "layer": 1}, {"des": "U8015", "x": 847.7, "y": -1472.17, "rot": 90, "layer": 1}, {"des": "U8026", "x": 1306.2, "y": -394.0, "rot": 90, "layer": 1}, {"des": "U8033", "x": 1306.2, "y": -1176.04, "rot": 90, "layer": 1}, {"des": "U8043", "x": 1306.2, "y": -1958.09, "rot": 90, "layer": 1}, {"des": "U8029", "x": 1750.3, "y": -394.01, "rot": 90, "layer": 1}, {"des": "U8034", "x": 1750.3, "y": -1176.03, "rot": 90, "layer": 1}, {"des": "U8046", "x": 1750.3, "y": -1958.06, "rot": 90, "layer": 1}, {"des": "U8038", "x": 2194.4, "y": -394.04, "rot": 90, "layer": 1}, {"des": "U8039", "x": 2194.4, "y": -1176.11, "rot": 90, "layer": 1}, {"des": "U8049", "x": 2194.4, "y": -1958.15, "rot": 90, "layer": 1}, {"des": "U8044", "x": 2638.5, "y": -394.03, "rot": 90, "layer": 1}, {"des": "U8047", "x": 2638.5, "y": -1176.09, "rot": 90, "layer": 1}, {"des": "U8050", "x": 2638.5, "y": -1958.16, "rot": 90, "layer": 1}, {"des": "U8048", "x": 3097.9, "y": -394.0, "rot": 90, "layer": 1}, {"des": "U8051", "x": 3097.9, "y": -1176.0, "rot": 90, "layer": 1}, {"des": "U8156", "x": 3097.9, "y": -1908.01, "rot": 90, "layer": 1}, {"des": "U8031", "x": 575.0, "y": -2590.0, "rot": 0, "layer": 1}, {"des": "U8041", "x": 1356.0, "y": -2590.0, "rot": 0, "layer": 1}, {"des": "U8125", "x": 2137.0, "y": -2590.0, "rot": 0, "layer": 1}, {"des": "U8129", "x": 2918.0, "y": -2590.0, "rot": 0, "layer": 1}, {"des": "U8032", "x": 575.0, "y": -3034.0, "rot": 0, "layer": 1}];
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
