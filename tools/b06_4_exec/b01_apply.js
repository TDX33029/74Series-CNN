const TARGET='8b2be0a7c5d0d05d';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(!doc||doc.uuid!==TARGET) return JSON.stringify({__error:'ABORT: wrong document '+(doc&&doc.uuid)});
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {}; for(const c of comps) byDes[c.getState_Designator()] = c;
const batch = [{"des": "LEDP1", "x": 3845.0, "y": -3146.0, "rot": 0, "layer": 1}, {"des": "LED_BUSY", "x": 3845.0, "y": -2954.0, "rot": 0, "layer": 1}, {"des": "LED_DATA0", "x": 3845.0, "y": -566.0, "rot": 0, "layer": 1}, {"des": "LED_IC_LAST", "x": 3845.0, "y": -2832.0, "rot": 0, "layer": 1}, {"des": "LED_IC_LAST_LO_N", "x": 3845.0, "y": -2710.0, "rot": 0, "layer": 1}, {"des": "LED_IMG_LAST", "x": 3845.0, "y": -2588.0, "rot": 0, "layer": 1}, {"des": "LED_KXKY_LAST", "x": 3845.0, "y": -2466.0, "rot": 0, "layer": 1}, {"des": "LED_KX_LAST", "x": 3845.0, "y": -2344.0, "rot": 0, "layer": 1}, {"des": "LED_KX_LAST_LO_N", "x": 3845.0, "y": -2222.0, "rot": 0, "layer": 1}, {"des": "LED_KY_LAST", "x": 3845.0, "y": -2100.0, "rot": 0, "layer": 1}, {"des": "LED_KY_LAST_LO_N", "x": 3845.0, "y": -1978.0, "rot": 0, "layer": 1}, {"des": "LED_LANE_LAST", "x": 3845.0, "y": -1856.0, "rot": 0, "layer": 1}, {"des": "LED_MAC_EN", "x": 3845.0, "y": -1734.0, "rot": 0, "layer": 1}, {"des": "LED_MEM_STAT_ACK", "x": 3845.0, "y": -1612.0, "rot": 0, "layer": 1}, {"des": "LED_MEM_STAT_BUSY", "x": 3845.0, "y": -1490.0, "rot": 0, "layer": 1}, {"des": "LED_MEM_STAT_DONE", "x": 3845.0, "y": -1368.0, "rot": 0, "layer": 1}, {"des": "LED_MEM_STAT_NCE", "x": 3845.0, "y": -1246.0, "rot": 0, "layer": 1}, {"des": "LED_OC_LAST", "x": 3845.0, "y": -1124.0, "rot": 0, "layer": 1}, {"des": "LED_OX_LAST", "x": 3845.0, "y": -1002.0, "rot": 0, "layer": 1}, {"des": "LED_OY_LAST", "x": 3845.0, "y": -880.0, "rot": 0, "layer": 1}, {"des": "LED_REQ_START_N", "x": 3845.0, "y": -758.0, "rot": 0, "layer": 1}, {"des": "Q6001", "x": 3655.0, "y": -566.0, "rot": 0, "layer": 2}, {"des": "Q6002", "x": 3655.0, "y": -2710.0, "rot": 0, "layer": 2}, {"des": "Q6003", "x": 3655.0, "y": -2222.0, "rot": 0, "layer": 2}, {"des": "Q6004", "x": 3655.0, "y": -1978.0, "rot": 0, "layer": 2}];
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
