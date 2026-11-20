const TARGET='57b3a17d097a9dc8';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const pick=['Q21002','R31003','LED_DATA0','RP1'];
const before={};
for(const des of pick){
  const c=comps.find(k=>k.getState_Designator()===des);
  before[des]={x:c.getState_X(),y:c.getState_Y(),rot:c.getState_Rotation(),layer:c.getState_Layer()};
  const a=c.toAsync(); a.setState_Rotation(90); a.setState_Layer(2); await a.done();
}
const out={};
for(const des of pick){
  const c=comps.find(k=>k.getState_Designator()===des);
  const pins=await c.toAsync().getAllPins();
  out[des]={x:c.getState_X(),y:c.getState_Y(),rot:c.getState_Rotation(),layer:c.getState_Layer(),
    pins:(pins||[]).map(p=>({n:p.padNumber,x:p.x,y:p.y,pad:p.pad,lay:p.layer,prot:p.rotation}))};
}
for(const des of pick){
  const c=comps.find(k=>k.getState_Designator()===des);
  const a=c.toAsync(); a.setState_Rotation(before[des].rot); a.setState_Layer(before[des].layer); await a.done();
}
return JSON.stringify({before,out});
