const TARGET='57b3a17d097a9dc8';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const plan = [
 ['U14007',450,-593],['U7050',450,-1373],['U7091',450,-2153],['U14006',450,-2884],
 ['U7092',845,-410],['U7095',845,-1190],['U7096',845,-1970],['U7097',845,-2750],
 ['U7100',1220,-410],['U7101',1220,-1190],['U7102',1220,-1970],['U7107',1220,-2750],
 ['U7105',1600,-410],['U7106',1600,-1190],['U7108',1600,-1970],['U7109',1600,-2750],
 ['U7113',1980,-499],['U7114',1980,-1503],['U7110',1980,-2383],
 ['U7115',2366,-499],['U14008',2366,-1379],['U14001',2366,-2333],
 ['U7120',2756,-410],['U7121',2756,-1190],['U14009',2756,-1970],['U14010',2756,-2750],
 ['U14002',3141,-410],['U14003',3141,-1090],['U14004',3141,-1770],['U7187',3141,-2450],
 ['U7123',3535,-493],['U7122',3535,-1473],['U14011',3535,-2453]
];
const comps = await eda.pcb_PrimitiveComponent.getAll();
let done=0, missing=[];
for (const [des,x,y] of plan){
  const c=comps.find(k=>k.getState_Designator()===des);
  if(!c){missing.push(des);continue;}
  const a=c.toAsync();
  a.setState_X(x); a.setState_Y(y); a.setState_Rotation(90); a.setState_Layer(1);
  await a.done(); done++;
}
return JSON.stringify({tag:'chips',done,missing});
