const TARGET='8895b32d49c2124b';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const plan=[
['R31010',3469.25,-1542.0,90,2],
['R31009',3620.75,-1542.0,90,2],
['R31025',3469.25,-2832.0,90,2],
['R31024',3620.75,-2832.0,90,2],
['R31021',3469.25,-2710.0,90,2],
['R31020',3620.75,-2710.0,90,2],
['R31019',3469.25,-2588.0,90,2],
['R31018',3620.75,-2588.0,90,2],
['R31027',3469.25,-2466.0,90,2],
['R31026',3620.75,-2466.0,90,2],
['R31006',3469.25,-1420.0,90,2],
['R31005',3620.75,-1420.0,90,2],
['R31013',3469.25,-2344.0,90,2],
['R31012',3620.75,-2344.0,90,2],
['R31029',3469.25,-1298.0,90,2],
['R31028',3620.75,-1298.0,90,2],
['R31031',3469.25,-1176.0,90,2],
['R31030',3620.75,-1176.0,90,2],
['R31033',3469.25,-1054.0,90,2],
['R31032',3620.75,-1054.0,90,2]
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
return JSON.stringify({tag:'r1',done,missing});
