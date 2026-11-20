const TARGET = '63e51bbf27830514';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const out=[];
for (const c of comps) {
  const d=String(c.getState_Designator());
  const pins=await c.toAsync().getAllPins();
  out.push({d, x:+c.getState_X().toFixed(3), y:+c.getState_Y().toFixed(3), r:c.getState_Rotation(), l:c.getState_Layer(),
    pins:pins.map(p=>({n:String(p.padNumber),x:+p.x.toFixed(3),y:+p.y.toFixed(3),pad:p.pad,net:p.net||''}))});
}
return out;
