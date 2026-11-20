const TARGET = '1595c28f09776867';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const out=[];
for (const c of comps) {
  const d=String(c.getState_Designator());
  if (!d.startsWith('U')) continue;
  const pins = await c.toAsync().getAllPins();
  out.push({d,x:c.getState_X(),y:c.getState_Y(),r:c.getState_Rotation(),
    pins:pins.map(p=>({n:String(p.padNumber),x:+p.x.toFixed(2),y:+p.y.toFixed(2),pad:p.pad}))});
}
return out;
