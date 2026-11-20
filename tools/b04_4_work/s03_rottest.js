const TARGET='927fcbdb96452313';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const c = comps.find(k=>k.getState_Designator()==='U7003');
const a=c.toAsync(); a.setState_Rotation(90); await a.done();
const comps2 = await eda.pcb_PrimitiveComponent.getAll();
const c2 = comps2.find(k=>k.getState_Designator()==='U7003');
const pins = await c2.toAsync().getAllPins();
return JSON.stringify({x:c2.getState_X(), y:c2.getState_Y(), rot:c2.getState_Rotation(),
  pins:(pins||[]).map(p=>({n:p.padNumber,x:p.x,y:p.y,pad:p.pad}))});
