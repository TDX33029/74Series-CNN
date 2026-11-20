const TARGET='1065a48992fe514e';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const plan = [
  ['U8068',358.73,-449.34,90],
  ['U8069',358.73,-1229.4,90],
  ['U8070',358.73,-2009.43,90],
  ['U8071',358.73,-2789.46,90],
  ['U8074',717.05,-489.35,90],
  ['U8075',717.05,-1269.42,90],
  ['U8076',717.05,-2049.45,90],
  ['U8077',717.05,-2829.5,90],
  ['U8066',1088.11,-529.8,90],
  ['U8067',1088.11,-1509.87,90],
  ['U8144',1088.11,-2339.92,90],
  ['U8072',1464.0,-569.79,90],
  ['U8073',1464.0,-1549.84,90],
  ['U8187',1464.0,-2379.89,90],
  ['U8082',1993.59,-709.27,90],
  ['U8083',1993.59,-2089.31,90],
  ['U8084',2684.9,-749.27,270],
  ['U8085',2684.9,-2129.29,270],
  ['U8090',3209.07,-419.31,90],
  ['U8091',3209.07,-1199.35,90],
  ['U8092',3209.07,-1979.41,90],
  ['U8093',3209.07,-2759.46,90],
  ['U8095',3577.68,-459.34,270],
  ['U8096',3577.68,-1239.39,270],
  ['U8097',3577.68,-2019.42,270],
  ['U8098',3577.68,-2799.49,270],
];
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {}; for (const c of comps) byDes[c.getState_Designator()] = c;
let n=0; const miss=[];
for (const [des,x,y,rot] of plan) {
  const c = byDes[des]; if (!c) { miss.push(des); continue; }
  const a = c.toAsync(); a.setState_X(x); a.setState_Y(y); a.setState_Rotation(rot); await a.done(); n++;
}
return { placed:n, missing:miss, total:plan.length };
