const TARGET='dbab2452244df91c';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(!doc||doc.uuid!==TARGET) return JSON.stringify({err:'wrong',cur:doc&&doc.uuid});
const r=await eda.pcb_Drc.check(true,false,true);
const arr=Array.isArray(r)?r:[];
const out=[];
for(const cat of arr){ if(String(cat.name).indexOf('Connection')>=0) continue; for(const s of (cat.list||[])){ for(const it of (s.list||[])){ out.push({cat:cat.name,sub:s.name,keys:Object.keys(it),it:it}); } } }
return JSON.stringify(out);

