const TARGET='8895b32d49c2124b';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const plan = [
 ['U7146',425,-510],['U7147',425,-1490],
 ['U7125',815,-455],['U7126',815,-1235],['U7127',815,-2015],
 ['U7128',1200,-405],['U7129',1200,-1185],['U7130',1200,-1965],['U7131',1200,-2745],
 ['U7046',1585,-455],['U7047',1585,-1235],['U7048',1585,-2015],
 ['U7043',1970,-405],['U7044',1970,-1185],['U7045',1970,-1965],['U7039',1970,-2745],
 ['U7041',2363,-455],['U7013',2363,-1235],['U7014',2363,-2015],['U7015',2363,-2795],
 ['U7016',2771,-510],['U7156',2771,-1490],['U14005',2771,-2320]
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
return JSON.stringify({done,missing});
