
const TARGET='57b3a17d097a9dc8';
const doc=await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(!doc||doc.uuid!==TARGET) return JSON.stringify({__error:'ABORT wrong doc',cur:(doc&&doc.uuid)||null});
const NEWY={'U14001':-2527.6, 'U14002':-1986.1, 'U14003':-1214.3, 'U14004':-442.5, 'U14006':-2824.9, 'U14007':-1218.2, 'U14008':-722.1, 'U14009':-1212.3, 'U14010':-408.8, 'U14011':-582.3, 'U7050':-2033.4, 'U7091':-414.9, 'U7092':-2009.8, 'U7095':-426.7, 'U7096':-1218.2, 'U7097':-2801.3, 'U7100':-418.6, 'U7101':-1223.4, 'U7102':-2028.2, 'U7105':-426.7, 'U7106':-1218.2, 'U7107':-2821.2, 'U7108':-2801.3, 'U7109':-2009.8, 'U7110':-1614.0, 'U7113':-712.2, 'U7114':-2515.8, 'U7115':-1635.7, 'U7120':-2015.7, 'U7121':-2819.2, 'U7122':-2645.7, 'U7123':-1614.0, 'U7187':-2771.8};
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
