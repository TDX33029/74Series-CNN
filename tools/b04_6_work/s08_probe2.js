const TARGET='8895b32d49c2124b';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const out={};
for (const des of ['R2','R4','R31005','R31006','RP1','Q1','LED1']){
  const c=comps.find(k=>k.getState_Designator()===des);
  let comp=c.component;
  out[des]={comp:comp?Object.keys(comp):null, name:c.getState_Name()};
  try{ out[des].componentStr=JSON.stringify(comp).slice(0,1500); }catch(e){}
  try{ out[des].other=JSON.stringify(c.getState_OtherProperty()).slice(0,800); }catch(e){}
}
return JSON.stringify(out);
