const TARGET='17506e5b22207bef';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(!doc||doc.uuid!==TARGET) return JSON.stringify({err:'wrong',cur:doc&&doc.uuid});
const r=await eda.pcb_Drc.check(true,false,true);
const arr=Array.isArray(r)?r:[];
const out=[];
for(const cat of arr){ if(String(cat.name).indexOf('Connection')>=0) continue; for(const s of (cat.list||[])){ for(const it of (s.list||[])){ out.push({cat:cat.name,sub:s.name,obj1:it.obj1,obj2:it.obj2,pos:it.pos,minD:it.explanation&&it.explanation.errData&&it.explanation.errData.minDistance}); } } }
return JSON.stringify(out);

