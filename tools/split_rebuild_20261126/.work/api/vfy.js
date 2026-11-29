const bs = await eda.dmt_Board.getAllBoardsInfo();
const t = bs.filter(x=>x.name&&x.name.startsWith("B04A-")).sort((a,b)=>parseInt(a.name.slice(5))-parseInt(b.name.slice(5)));
const res=[];
for(const b of t){
  await eda.dmt_EditorControl.openDocument(b.pcb.uuid);
  const comps=await eda.pcb_PrimitiveComponent.getAll();
  const m={};
  for(const c of comps){
    const d=c.getState_Designator()||"";
    if(d==="J1"||d==="J2"||d==="J3"||d==="J4") m[d]={L:c.getState_Layer(),x:Math.round(c.getState_X()),y:Math.round(c.getState_Y())};
  }
  let why=[];
  for(const k of ["J1","J2","J3","J4"]) if(!m[k]) why.push("缺"+k);
  if(!why.length){
    if(m.J1.L!==1) why.push("J1非正面");
    if(m.J2.L!==1) why.push("J2非正面");
    if(m.J3.L!==2) why.push("J3非背面");
    if(m.J4.L!==2) why.push("J4非背面");
    if(m.J1.x!==m.J3.x||m.J1.y!==m.J3.y) why.push("J1J3不对齐");
    if(m.J2.x!==m.J4.x||m.J2.y!==m.J4.y) why.push("J2J4不对齐");
  }
  res.push({b:b.name,ok:why.length===0,why:why.join(","),y1:m.J1?m.J1.y:null,y2:m.J2?m.J2.y:null,total:comps.length});
}
return res;
