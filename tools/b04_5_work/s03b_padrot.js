const TARGET='4f27caeb9456f979';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
async function raw(des){ const c=(await eda.pcb_PrimitiveComponent.getAll()).find(k=>k.getState_Designator()===des);
  const pins=await c.toAsync().getAllPins();
  return {rot:c.getState_Rotation(), x:c.getState_X(), y:c.getState_Y(),
    pads:pins.slice(0,3).map(p=>({n:p.padNumber,layer:p.layer,rot:p.rotation,pad:p.pad,x:p.x,y:p.y}))};
}
const a = await raw('U14012');
const c=(await eda.pcb_PrimitiveComponent.getAll()).find(k=>k.getState_Designator()==='U14012');
const t=c.toAsync(); t.setState_Rotation(90); await t.done();
const b = await raw('U14012');
const c2=(await eda.pcb_PrimitiveComponent.getAll()).find(k=>k.getState_Designator()==='U14012');
const t2=c2.toAsync(); t2.setState_Rotation(0); await t2.done();
return JSON.stringify({at0:a, at90:b});
