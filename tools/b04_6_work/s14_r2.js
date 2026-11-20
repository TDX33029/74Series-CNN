const TARGET='8895b32d49c2124b';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const plan=[
['R31035',3469.25,-1054.0,90,2],
['R31034',3620.75,-1054.0,90,2],
['R31037',3469.25,-932.0,90,2],
['R31036',3620.75,-932.0,90,2],
['R31039',3469.25,-810.0,90,2],
['R31038',3620.75,-810.0,90,2],
['R31041',3469.25,-688.0,90,2],
['R31040',3620.75,-688.0,90,2],
['R2',3469.25,-2344.0,90,2],
['R31011',3620.75,-2344.0,90,2],
['R31017',3469.25,-2222.0,90,2],
['R31016',3620.75,-2222.0,90,2],
['R4',3469.25,-2100.0,90,2],
['R3',3620.75,-2100.0,90,2],
['R31015',3469.25,-1978.0,90,2],
['R31014',3620.75,-1978.0,90,2],
['R31023',3469.25,-1856.0,90,2],
['R31022',3620.75,-1856.0,90,2],
['RP1',3545,-3146.0,90,2],
['R1',3469.25,-450.0,90,2]
];
const comps = await eda.pcb_PrimitiveComponent.getAll();
let done=0, missing=[];
for (const [des,x,y,rot,lay] of plan){
  const c=comps.find(k=>k.getState_Designator()===des);
  if(!c){missing.push(des);continue;}
  const a=c.toAsync();
  a.setState_X(x); a.setState_Y(y); a.setState_Rotation(rot); a.setState_Layer(lay);
  await a.done(); done++;
}
return JSON.stringify({tag:'r2',done,missing});
