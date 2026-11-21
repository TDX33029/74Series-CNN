
const TARGET='57b3a17d097a9dc8';
const doc=await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(!doc||doc.uuid!==TARGET) return JSON.stringify({__error:'ABORT wrong doc',cur:(doc&&doc.uuid)||null});
const NEWY={'U14001':-2809.0, 'U14002':-416.3, 'U14003':-414.9, 'U14004':-1186.7, 'U14006':-408.8, 'U14007':-2015.5, 'U14008':-418.6, 'U14009':-2822.4, 'U14010':-409.6, 'U14011':-2645.7, 'U7050':-1200.3, 'U7091':-2013.5, 'U7092':-2013.1, 'U7095':-1221.9, 'U7096':-1968.4, 'U7097':-2760.0, 'U7100':-2021.6, 'U7101':-1209.7, 'U7102':-2816.4, 'U7105':-1614.0, 'U7106':-1218.2, 'U7107':-2824.9, 'U7108':-2525.6, 'U7109':-722.1, 'U7110':-426.7, 'U7113':-1623.9, 'U7114':-2515.7, 'U7115':-712.2, 'U7120':-1213.9, 'U7121':-2018.1, 'U7122':-1614.0, 'U7123':-582.3, 'U7187':-2808.9};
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
