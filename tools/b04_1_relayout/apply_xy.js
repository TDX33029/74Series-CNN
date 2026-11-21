
const TARGET='57b3a17d097a9dc8';
const doc=await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(!doc||doc.uuid!==TARGET) return JSON.stringify({__error:'ABORT wrong doc',cur:(doc&&doc.uuid)||null});
const NEW={'U14001':[2756,-2809.0], 'U14002':[845,-416.3], 'U14003':[450,-414.9], 'U14004':[450,-1186.7], 'U14006':[2756,-408.8], 'U14007':[2756,-2015.5], 'U14008':[1220,-418.6], 'U14009':[3141,-2822.4], 'U14010':[3141,-409.6], 'U14011':[3535,-2645.7], 'U7050':[2756,-1200.3], 'U7091':[1220,-2013.5], 'U7092':[845,-2013.1], 'U7095':[1220,-1221.9], 'U7096':[450,-1968.4], 'U7097':[450,-2760.0], 'U7100':[1600,-2021.6], 'U7101':[845,-1209.7], 'U7102':[845,-2816.4], 'U7105':[1980,-1614.0], 'U7106':[1600,-1218.2], 'U7107':[1600,-2824.9], 'U7108':[2366,-2525.6], 'U7109':[2366,-722.1], 'U7110':[1600,-426.7], 'U7113':[2366,-1623.9], 'U7114':[1980,-2515.7], 'U7115':[1980,-712.2], 'U7120':[3141,-1213.9], 'U7121':[3141,-2018.1], 'U7122':[3535,-1614.0], 'U7123':[3535,-582.3], 'U7187':[1220,-2808.9]};
const comps=await eda.pcb_PrimitiveComponent.getAll();
const by=Object.fromEntries(comps.map(c=>[c.getState_Designator(),c]));
const applied=[];const missing=[];
for(const [des,p] of Object.entries(NEW)){
  const c=by[des];
  if(!c){missing.push(des);continue;}
  const a=c.toAsync(); a.setState_X(p[0]); a.setState_Y(p[1]); await a.done();
  applied.push(des);
}
let saved=false,saveErr=null;
try{saved=await eda.pcb_Document.save();}catch(e){saveErr=String(e);}
const check=await eda.pcb_PrimitiveComponent.getAll();
const rb=Object.fromEntries(check.map(c=>[c.getState_Designator(),c]));
const verify=[];
for(const [des,p] of Object.entries(NEW)){
  const c=rb[des];
  verify.push({des,tx:p[0],ty:p[1],ax:c?Math.round(c.getState_X()*100)/100:null,ay:c?Math.round(c.getState_Y()*100)/100:null});
}
return JSON.stringify({applied:applied.length,missing,saved,saveErr,verify});
