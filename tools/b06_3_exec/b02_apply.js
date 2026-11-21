const TARGET='3faffcdc699b4571';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(!doc||doc.uuid!==TARGET) return JSON.stringify({__error:'ABORT: wrong document '+(doc&&doc.uuid)});
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {}; for(const c of comps) byDes[c.getState_Designator()] = c;
const batch = [{"des": "U8102", "x": 2780.22, "y": -1954.16, "rot": 90, "layer": 1}, {"des": "U8103", "x": 2780.22, "y": -2734.23, "rot": 90, "layer": 1}, {"des": "U15007", "x": 3149.08, "y": -394.03, "rot": 90, "layer": 1}, {"des": "U15008", "x": 3149.08, "y": -1174.1, "rot": 90, "layer": 1}, {"des": "U15009", "x": 3149.08, "y": -1954.16, "rot": 90, "layer": 1}, {"des": "U15010", "x": 3149.08, "y": -2734.19, "rot": 90, "layer": 1}, {"des": "LEDP1", "x": 3845.5, "y": -3140.0, "rot": 0, "layer": 1}, {"des": "LED_ACC10", "x": 3845.5, "y": -2948.0, "rot": 0, "layer": 1}, {"des": "LED_ACC11", "x": 3845.5, "y": -2826.0, "rot": 0, "layer": 1}, {"des": "LED_ACC12", "x": 3845.5, "y": -2704.0, "rot": 0, "layer": 1}, {"des": "LED_ACC13", "x": 3845.5, "y": -2582.0, "rot": 0, "layer": 1}, {"des": "LED_ACC15", "x": 3845.5, "y": -2460.0, "rot": 0, "layer": 1}, {"des": "LED_ACC16", "x": 3845.5, "y": -2338.0, "rot": 0, "layer": 1}, {"des": "LED_ACC18", "x": 3845.5, "y": -2216.0, "rot": 0, "layer": 1}, {"des": "LED_RQ_BUSY1", "x": 3845.5, "y": -2094.0, "rot": 0, "layer": 1}, {"des": "LED_RQ_HIGH", "x": 3845.5, "y": -1972.0, "rot": 0, "layer": 1}, {"des": "LED_DATA1", "x": 3845.5, "y": -1780.0, "rot": 0, "layer": 1}, {"des": "LED_DATA2", "x": 3845.5, "y": -1658.0, "rot": 0, "layer": 1}, {"des": "LED_DATA3", "x": 3845.5, "y": -1536.0, "rot": 0, "layer": 1}, {"des": "LED_DATA6", "x": 3845.5, "y": -1414.0, "rot": 0, "layer": 1}, {"des": "LED_RQ_HIGH_L0_0", "x": 3845.5, "y": -1292.0, "rot": 0, "layer": 1}, {"des": "LED_RQ_HIGH_L0_1", "x": 3845.5, "y": -1170.0, "rot": 0, "layer": 1}, {"des": "LED_RQ_HIGH_L0_2", "x": 3845.5, "y": -1048.0, "rot": 0, "layer": 1}, {"des": "LED_RQ_HIGH_L0_3", "x": 3845.5, "y": -926.0, "rot": 0, "layer": 1}, {"des": "LED_RQ_HIGH_L0_4", "x": 3845.5, "y": -804.0, "rot": 0, "layer": 1}];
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
