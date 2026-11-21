const TARGET='3faffcdc699b4571';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(!doc||doc.uuid!==TARGET) return JSON.stringify({__error:'ABORT: wrong document '+(doc&&doc.uuid)});
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {}; for(const c of comps) byDes[c.getState_Designator()] = c;
const batch = [{"des": "U8123", "x": 379.76, "y": -491.31, "rot": 90, "layer": 1}, {"des": "U8122", "x": 379.76, "y": -1471.36, "rot": 90, "layer": 1}, {"des": "U15011", "x": 379.76, "y": -2451.43, "rot": 90, "layer": 1}, {"des": "U8120", "x": 796.16, "y": -394.04, "rot": 90, "layer": 1}, {"des": "U8121", "x": 796.16, "y": -1174.08, "rot": 90, "layer": 1}, {"des": "U15006", "x": 796.16, "y": -1904.13, "rot": 90, "layer": 1}, {"des": "U15013", "x": 796.16, "y": -2584.21, "rot": 90, "layer": 1}, {"des": "U8104", "x": 1206.28, "y": -394.01, "rot": 90, "layer": 1}, {"des": "U8112", "x": 1206.28, "y": -1274.07, "rot": 90, "layer": 1}, {"des": "U8105", "x": 1206.28, "y": -2154.12, "rot": 90, "layer": 1}, {"des": "U15004", "x": 1206.28, "y": -2884.14, "rot": 90, "layer": 1}, {"des": "U8106", "x": 1601.04, "y": -394.03, "rot": 90, "layer": 1}, {"des": "U8113", "x": 1601.04, "y": -1274.07, "rot": 90, "layer": 1}, {"des": "U8107", "x": 1601.04, "y": -2154.09, "rot": 90, "layer": 1}, {"des": "U15003", "x": 1601.04, "y": -2884.13, "rot": 90, "layer": 1}, {"des": "U8108", "x": 1995.8, "y": -394.01, "rot": 90, "layer": 1}, {"des": "U8114", "x": 1995.8, "y": -1274.06, "rot": 90, "layer": 1}, {"des": "U8109", "x": 1995.8, "y": -2154.14, "rot": 90, "layer": 1}, {"des": "U15001", "x": 1995.8, "y": -2884.23, "rot": 90, "layer": 1}, {"des": "U8110", "x": 2390.56, "y": -394.02, "rot": 90, "layer": 1}, {"des": "U8115", "x": 2390.56, "y": -1274.05, "rot": 90, "layer": 1}, {"des": "U8111", "x": 2390.56, "y": -2154.1, "rot": 90, "layer": 1}, {"des": "U15002", "x": 2390.56, "y": -2884.18, "rot": 90, "layer": 1}, {"des": "U8100", "x": 2780.22, "y": -394.05, "rot": 90, "layer": 1}, {"des": "U8101", "x": 2780.22, "y": -1174.11, "rot": 90, "layer": 1}];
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
