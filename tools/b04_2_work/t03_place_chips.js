const TARGET = '1595c28f09776867';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const plan = [
 // c1 x=381.3 (3x20p)
 ['U7049',381.3,-500],['U7052',381.3,-1500],['U7053',381.3,-2500],
 // c2 x=763.9 (3x20p) +50 stagger
 ['U7054',763.9,-550],['U7059',763.9,-1550],['U7060',763.9,-2550],
 // c3 x=1128.1 (4x16p)
 ['U7051',1128.1,-400],['U7055',1128.1,-1200],['U7056',1128.1,-2000],['U7057',1128.1,-2800],
 // c4 x=1496.9 (4x16p) aligned w/ c3
 ['U7058',1496.9,-400],['U7061',1496.9,-1200],['U7062',1496.9,-2000],['U7063',1496.9,-2800],
 // c5 x=2011.9 (2x28p)
 ['U7077',2011.9,-750],['U7078',2011.9,-2150],
 // c6 x=2694.1 (2x28p) +50 stagger
 ['U7079',2694.1,-800],['U7080',2694.1,-2200],
 // c7 x=3214.2 (16/16/16/14)
 ['U7064',3214.2,-450],['U7067',3214.2,-1250],['U7085',3214.2,-2050],['U7186',3214.2,-2800],
 // c8 x=3567.1 (3x16p)
 ['U7086',3567.1,-500],['U7087',3567.1,-1300],['U7088',3567.1,-2100]
];
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {};
for (const c of comps) byDes[String(c.getState_Designator())]=c;
const done=[], missing=[];
for (const [des,x,y] of plan) {
  const c = byDes[des];
  if (!c) { missing.push(des); continue; }
  const a = c.toAsync();
  a.setState_X(x); a.setState_Y(y); a.setState_Rotation(90); a.setState_Layer(1);
  await a.done();
  done.push(des);
}
const rb=[];
for (const [des] of plan) {
  const c=byDes[des]; if(!c) continue;
  rb.push({d:des,x:Math.round(c.getState_X()*100)/100,y:Math.round(c.getState_Y()*100)/100,r:c.getState_Rotation(),l:c.getState_Layer()});
}
return {placed:done.length,missing,rb};
