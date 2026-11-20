const TARGET='8895b32d49c2124b';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const out={};
for(const c of comps){
  const des=c.getState_Designator();
  if(!(des.startsWith('R')||des.startsWith('Q')||des.startsWith('LED'))) continue;
  let val='';
  try{ const o=c.getState_OtherProperty(); val=(o&&o.Value)||''; }catch(e){}
  const comp=c.component||{};
  out[des]={value:val, dev:comp.name||''};
}
return JSON.stringify(out);
