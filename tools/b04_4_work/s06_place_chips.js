const TARGET='927fcbdb96452313';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const plan = [["U7003", 385, -405.5], ["U7004", 385, -1185.58], ["U7005", 2737, -499.6], ["U7006", 2345, -1238.53], ["U7007", 2345, -2018.55], ["U7008", 3137, -549.55], ["U7009", 385, -1965.64], ["U7010", 2737, -1479.67], ["U7011", 385, -2745.68], ["U7012", 2737, -2459.72], ["U7020", 3137, -1379.56], ["U7021", 3137, -2059.61], ["U7023", 3545, -358.53], ["U7024", 777, -443.53], ["U7025", 777, -1223.56], ["U7026", 1169, -2758.51], ["U7027", 1953, -1978.69], ["U7028", 1561, -2798.62], ["U7029", 1561, -2018.58], ["U7030", 1953, -418.54], ["U7031", 1561, -458.51], ["U7032", 1561, -1238.55], ["U7033", 1953, -1198.62], ["U7034", 1169, -1198.5], ["U7035", 1953, -2758.76], ["U7036", 1169, -418.5], ["U7037", 2345, -458.51], ["U7038", 777, -2003.59], ["U7040", 777, -2783.63], ["U7042", 1169, -1978.5], ["U7124", 2345, -2798.57], ["U7155", 3545, -1038.58], ["U7157", 3545, -1718.63]];
let done=0, missing=[];
for (const [des,x,y] of plan){
  const c = comps.find(k=>k.getState_Designator()===des);
  if(!c){ missing.push(des); continue; }
  const a=c.toAsync(); a.setState_X(x); a.setState_Y(y); a.setState_Rotation(90); await a.done(); done++;
}
return JSON.stringify({placed:done, missing});
