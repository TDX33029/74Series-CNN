const TARGET='1065a48992fe514e';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const plan = [
  ['U8068',359.01,-449.34,90],['U8069',359.01,-1229.4,90],['U8070',359.01,-2009.43,90],['U8071',359.01,-2789.46,90],
  ['U8074',718.06,-489.35,90],['U8075',718.06,-1269.42,90],['U8076',718.06,-2049.45,90],['U8077',718.06,-2829.5,90],
  ['U8066',1086.10,-529.8,90],['U8067',1086.10,-1509.87,90],
  ['U8072',1462.40,-569.79,90],['U8073',1462.40,-1549.84,90],['U8187',1462.40,-2379.89,90],
  ['U8082',1996.17,-709.27,90],['U8083',1996.17,-2089.31,90],
  ['U8084',2687.33,-749.27,270],['U8085',2687.33,-2129.29,270],
  ['U8090',3217.46,-419.31,90],['U8091',3217.46,-1199.35,90],['U8092',3217.46,-1979.41,90],['U8093',3217.46,-2759.46,90],
  ['U8095',3585.99,-459.34,270],['U8096',3585.99,-1239.39,270],['U8097',3585.99,-2019.42,270],['U8098',3585.99,-2799.49,270],
  ['U8144',2010,-3022,0]
];
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {}; for (const c of comps) byDes[c.getState_Designator()] = c;
let n=0; const miss=[];
for (const [des,x,y,rot] of plan) {
  const c = byDes[des]; if (!c) { miss.push(des); continue; }
  const a = c.toAsync(); a.setState_X(x); a.setState_Y(y); a.setState_Rotation(rot); await a.done(); n++;
}
return { placed:n, missing:miss, total:plan.length };
