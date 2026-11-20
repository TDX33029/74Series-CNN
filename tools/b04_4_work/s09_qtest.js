const TARGET='927fcbdb96452313';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
for (const [des,x,y,rot,layer] of [['Q4003',3548,-3146,90,2],['Q4004',3548,-3024,90,2]]){
  const c=comps.find(k=>k.getState_Designator()===des);
  const a=c.toAsync(); a.setState_X(x); a.setState_Y(y); a.setState_Rotation(rot); a.setState_Layer(layer); await a.done();
}
const comps2 = await eda.pcb_PrimitiveComponent.getAll();
const c=comps2.find(k=>k.getState_Designator()==='Q4003');
const pins=await c.toAsync().getAllPins();
return JSON.stringify({layer:c.getState_Layer(), rot:c.getState_Rotation(), pins:(pins||[]).map(p=>({n:p.padNumber,x:Math.round(p.x*100)/100,y:Math.round(p.y*100)/100,pad:p.pad}))});
