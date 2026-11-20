const TARGET='8895b32d49c2124b';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const plan=[
['Q21005',3545,-1664.0,90,2],
['Q21013',3545,-2954.0,90,2],
['Q21011',3545,-2832.0,90,2],
['Q21010',3545,-2710.0,90,2],
['Q21014',3545,-2588.0,90,2],
['Q21003',3545,-1542.0,90,2],
['Q21007',3545,-2466.0,90,2],
['Q21015',3545,-1420.0,90,2],
['Q21016',3545,-1298.0,90,2],
['Q21017',3545,-1176.0,90,2],
['Q21018',3545,-1054.0,90,2],
['Q21019',3545,-932.0,90,2],
['Q21020',3545,-810.0,90,2],
['Q21021',3545,-688.0,90,2],
['Q21006',3545,-2344.0,90,2],
['Q21009',3545,-2222.0,90,2],
['Q1',3545,-2100.0,90,2],
['Q21008',3545,-1978.0,90,2],
['Q21012',3545,-1856.0,90,2]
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
return JSON.stringify({tag:'q',done,missing});
