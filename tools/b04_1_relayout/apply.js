
const TARGET='57b3a17d097a9dc8';
const doc=await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(!doc||doc.uuid!==TARGET) return JSON.stringify({__error:'ABORT wrong doc',cur:(doc&&doc.uuid)||null});
const NEWY={'U14001':-2354.8, 'U14002':-351.2, 'U14003':-1113.0, 'U14004':-1874.8, 'U14006':-2884.7, 'U14007':-516.5, 'U14008':-1400.8, 'U14009':-2003.6, 'U14010':-2808.7, 'U14011':-2541.1, 'U7050':-1321.6, 'U7091':-2115.0, 'U7092':-407.7, 'U7095':-1189.2, 'U7096':-1970.8, 'U7097':-2775.8, 'U7100':-393.3, 'U7101':-1198.4, 'U7102':-2003.6, 'U7105':-407.7, 'U7106':-1189.2, 'U7107':-2813.6, 'U7108':-1970.8, 'U7109':-2752.3, 'U7110':-2394.8, 'U7113':-499.0, 'U7114':-1503.0, 'U7115':-497.3, 'U7120':-393.3, 'U7121':-1198.4, 'U7122':-1519.4, 'U7123':-497.8, 'U7187':-2650.5};
const comps=await eda.pcb_PrimitiveComponent.getAll();
const by=Object.fromEntries(comps.map(c=>[c.getState_Designator(),c]));
const applied=[];const missing=[];
for(const [des,ny] of Object.entries(NEWY)){
  const c=by[des];
  if(!c){missing.push(des);continue;}
  const a=c.toAsync(); a.setState_Y(ny); await a.done();
  applied.push(des);
}
// 保存
let saved=false;let saveErr=null;
try{ saved=await eda.pcb_Document.save(); }catch(e){ saveErr=String(e); }
// 回读验证
const check=await eda.pcb_PrimitiveComponent.getAll();
const rb=Object.fromEntries(check.map(c=>[c.getState_Designator(),c]));
const verify=[];
for(const [des,ny] of Object.entries(NEWY)){
  const c=rb[des];
  verify.push({des, target:ny, actual:c?Math.round(c.getState_Y()*100)/100:null});
}
return JSON.stringify({applied:applied.length, missing, saved, saveErr, verify});
