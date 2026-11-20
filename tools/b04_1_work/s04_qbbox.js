const TARGET='57b3a17d097a9dc8';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const c = comps.find(k=>k.getState_Designator()==='Q21002');
const before={x:c.getState_X(),y:c.getState_Y(),rot:c.getState_Rotation(),layer:c.getState_Layer()};
const a=c.toAsync(); a.setState_Rotation(90); a.setState_Layer(2); await a.done();
const c2 = (await eda.pcb_PrimitiveComponent.getAll()).find(k=>k.getState_Designator()==='Q21002');
const pins=await c2.toAsync().getAllPins();
const out=[];
for(const p of pins){
  const bb=await eda.pcb_Primitive.getPrimitivesBBox([p]);
  out.push({n:p.padNumber,x:p.x,y:p.y,pad:p.pad,prot:p.rotation,bb});
}
const c3 = (await eda.pcb_PrimitiveComponent.getAll()).find(k=>k.getState_Designator()==='Q21002');
const a2=c3.toAsync(); a2.setState_Rotation(before.rot); a2.setState_Layer(before.layer); await a2.done();
return JSON.stringify({before,out});
