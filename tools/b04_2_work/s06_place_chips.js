const TARGET = '1595c28f09776867';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const plan = [
 ['U7049',381.3,-500],['U7052',381.3,-1480],['U7053',381.3,-2460],
 ['U7054',753.6,-550],['U7059',753.6,-1530],['U7060',753.6,-2510],
 ['U7051',1108.6,-410],['U7055',1108.6,-1190],['U7056',1108.6,-1970],['U7057',1108.6,-2750],
 ['U7058',1445.9,-460],['U7061',1445.9,-1240],['U7062',1445.9,-2020],['U7063',1445.9,-2800],
 ['U7077',1951.0,-700],['U7078',1951.0,-2080],
 ['U7079',2623.6,-750],['U7080',2623.6,-2130],
 ['U7064',3128.7,-410],['U7067',3128.7,-1190],['U7186',3128.7,-1920],['U7085',3128.7,-2650],
 ['U7086',3466.0,-460],['U7087',3466.0,-1240],['U7088',3466.0,-2020]
];
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {};
for (const c of comps) byDes[c.getState_Designator()]=c;
const done=[], missing=[];
for (const [des,x,y] of plan) {
  const c = byDes[des];
  if (!c) { missing.push(des); continue; }
  const a = c.toAsync();
  a.setState_X(x); a.setState_Y(y); a.setState_Rotation(90); a.setState_Layer(1);
  await a.done();
  done.push(des);
}
// readback
const rb=[];
for (const [des] of plan) {
  const c=byDes[des]; if(!c) continue;
  rb.push({d:des,x:Math.round(c.getState_X()*10)/10,y:Math.round(c.getState_Y()*10)/10,r:c.getState_Rotation(),l:c.getState_Layer()});
}
return {placed:done.length,missing,rb};
