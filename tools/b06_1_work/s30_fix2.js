const TARGET='1065a48992fe514e';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const plan = [
  ['U8072',1462.90,-569.79,90],['U8073',1462.90,-1549.84,90],['U8187',1462.90,-2379.89,90],
  ['U8082',1996.67,-709.27,90],['U8083',1996.67,-2089.31,90],
  ['U8084',2687.83,-749.27,270],['U8085',2687.83,-2129.29,270],
  ['U8090',3217.96,-419.31,90],['U8091',3217.96,-1199.35,90],['U8092',3217.96,-1979.41,90],['U8093',3217.96,-2759.46,90],
  ['U8095',3585.99,-459.34,270],['U8096',3585.99,-1239.39,270],['U8097',3585.99,-2019.42,270],['U8098',3585.99,-2799.49,270]
];
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {}; for (const c of comps) byDes[c.getState_Designator()] = c;
let n=0;
for (const [des,x,y,rot] of plan) { const c=byDes[des]; const a=c.toAsync(); a.setState_X(x); a.setState_Y(y); a.setState_Rotation(rot); await a.done(); n++; }
return { moved:n };
