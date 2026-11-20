const TARGET='8895b32d49c2124b';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const c = comps.find(k=>k.getState_Designator()==='R2');
const names=[];
for (const k in c){ names.push('own:'+k+'='+String(c[k]).slice(0,60)); }
let proto=Object.getPrototypeOf(c); let lvl=0;
while(proto && lvl<3){ for(const k of Object.getOwnPropertyNames(proto)){ if(!k.startsWith('__')) names.push('p'+lvl+':'+k); } proto=Object.getPrototypeOf(proto); lvl++; }
let vals={};
for (const m of ['getState_Value','getState_Comment','getState_Name','getState_Device','getState_Footprint','getState_ManufacturerPart','getState_SupplierPart','getState_Attributes']){
  try{ if(typeof c[m]==='function'){ const v=await c[m](); vals[m]=v; } }catch(e){ vals[m]='ERR '+e; }
}
return JSON.stringify({names, vals});
