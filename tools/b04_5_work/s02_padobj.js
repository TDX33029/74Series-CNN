const TARGET='4f27caeb9456f979';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const c = comps.find(k=>k.getState_Designator()==='U14012');
const pins = await c.toAsync().getAllPins();
const p0 = pins[0];
let keys=[]; try{keys=Object.keys(p0);}catch(e){}
let stateKeys=[];
for (const k of keys){ if(typeof p0[k]!=='function'){} }
const gk = keys.filter(k=>k.startsWith('getState_'));
const vals={}; for(const k of gk){ try{ vals[k]=p0[k](); }catch(e){ vals[k]='ERR'; } }
return JSON.stringify({keys, gk, vals});
