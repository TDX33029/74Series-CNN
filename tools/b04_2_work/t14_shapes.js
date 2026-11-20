const TARGET = '1595c28f09776867';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const out={};
for (const c of comps) {
  const d=String(c.getState_Designator());
  if (!['U7085','U7086','U7088','U7058','U7079','U7080'].includes(d)) continue;
  const pins=await c.toAsync().getAllPins();
  const shapes={};
  for (const p of pins){const k=JSON.stringify(p.pad); shapes[k]=(shapes[k]||0)+1;}
  out[d]={shapes, sample:pins.slice(0,2).map(p=>({n:p.padNumber,x:p.x,y:p.y,pad:p.pad,hole:p.hole}))};
}
return out;
