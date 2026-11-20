const TARGET='8895b32d49c2124b';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const pick=['Q1','R1','RP1'];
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
const c2=comps.find(k=>k.getState_Designator()==='R1');
return JSON.stringify({out, r1other:JSON.stringify(c2.getState_OtherProperty()).slice(0,500)});
