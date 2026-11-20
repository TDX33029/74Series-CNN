const TARGET='8895b32d49c2124b';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const r = await eda.pcb_Drc.check(true, false, true);
const arr = Array.isArray(r) ? r : [];
const out = arr.map(c=>({name:c.name, n:(c.list||[]).reduce((s,sub)=>s+((sub.list&&sub.list.length)||0),0)}));
const cl = arr.find(c=>/Clearance/i.test(c.name||''));
let samples=[];
if (cl){ for (const sub of (cl.list||[])){ for(const it of (sub.list||[])){ if(samples.length<100) samples.push({t:sub.name, obj1:it.obj1, obj2:it.obj2, d:it.errData&&it.errData.minDistance, pos:it.errData&&it.errData.position}); } } }
return JSON.stringify({summary:out, clearanceSamples:samples});
