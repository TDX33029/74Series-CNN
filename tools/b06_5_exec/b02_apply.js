const TARGET='8f37d401e8303546';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(!doc||doc.uuid!==TARGET) return JSON.stringify({__error:'ABORT: wrong document '+(doc&&doc.uuid)});
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {}; for(const c of comps) byDes[c.getState_Designator()] = c;
const batch = [{"des": "U8042", "x": 1356.0, "y": -3034.0, "rot": 0, "layer": 1}, {"des": "U8126", "x": 2137.0, "y": -3034.0, "rot": 0, "layer": 1}, {"des": "U8130", "x": 2918.0, "y": -3034.0, "rot": 0, "layer": 1}, {"des": "LEDP1", "x": 3845.0, "y": -3146.0, "rot": 0, "layer": 1}, {"des": "LED_ACC14", "x": 3845.0, "y": -2954.0, "rot": 0, "layer": 1}, {"des": "LED_ACC17", "x": 3845.0, "y": -2832.0, "rot": 0, "layer": 1}, {"des": "LED_ACC24", "x": 3845.0, "y": -2710.0, "rot": 0, "layer": 1}, {"des": "LED_CNT_RESET_N", "x": 3845.0, "y": -2588.0, "rot": 0, "layer": 1}, {"des": "LED_MEM_STAT_NWE", "x": 3845.0, "y": -2466.0, "rot": 0, "layer": 1}, {"des": "LED_OC_EN", "x": 3845.0, "y": -2344.0, "rot": 0, "layer": 1}, {"des": "LED_OC_LAST_LO_N", "x": 3845.0, "y": -2222.0, "rot": 0, "layer": 1}, {"des": "LED_OC_PE_N", "x": 3845.0, "y": -2100.0, "rot": 0, "layer": 1}, {"des": "LED_OUT_STB", "x": 3845.0, "y": -1978.0, "rot": 0, "layer": 1}, {"des": "LED_REQ_QSTB", "x": 3845.0, "y": -1856.0, "rot": 0, "layer": 1}, {"des": "LED_SP_LAST", "x": 3845.0, "y": -1734.0, "rot": 0, "layer": 1}, {"des": "LED_SP_LAST_LO_N", "x": 3845.0, "y": -1612.0, "rot": 0, "layer": 1}, {"des": "LED_SP_PE_N", "x": 3845.0, "y": -1490.0, "rot": 0, "layer": 1}, {"des": "LED_ADD_SEL0", "x": 3845.0, "y": -1298.0, "rot": 0, "layer": 1}, {"des": "LED_ADD_SEL1", "x": 3845.0, "y": -1176.0, "rot": 0, "layer": 1}, {"des": "LED_INA_C1", "x": 3845.0, "y": -1054.0, "rot": 0, "layer": 1}, {"des": "LED_IN_ADDR10", "x": 3845.0, "y": -932.0, "rot": 0, "layer": 1}, {"des": "LED_IN_ADDR4", "x": 3845.0, "y": -810.0, "rot": 0, "layer": 1}, {"des": "LED_IN_ADDR5", "x": 3845.0, "y": -688.0, "rot": 0, "layer": 1}, {"des": "LED_IN_ADDR6", "x": 3845.0, "y": -566.0, "rot": 0, "layer": 1}, {"des": "RP1", "x": 3640.0, "y": -3146.0, "rot": 90, "layer": 2}];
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
