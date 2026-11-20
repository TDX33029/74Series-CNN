const TARGET='8895b32d49c2124b';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const out=[];
for (const c of comps){
  const des=c.getState_Designator();
  if(!des.startsWith('U')) continue;
  const pins=await c.toAsync().getAllPins();
  let xmin=1e9,xmax=-1e9,ymin=1e9,ymax=-1e9;
  for(const p of pins){xmin=Math.min(xmin,p.x);xmax=Math.max(xmax,p.x);ymin=Math.min(ymin,p.y);ymax=Math.max(ymax,p.y);}
  out.push({des,x:c.getState_X(),y:c.getState_Y(),rot:c.getState_Rotation(),layer:c.getState_Layer(),
    padx:[xmin,xmax],pady:[ymin,ymax]});
}
const r = await eda.pcb_Drc.check(true,false,true);
const arr = Array.isArray(r)?r:[];
let nlerr=[];
const nl=arr.find(c=>/Netlist/i.test(c.name||''));
if(nl){ for(const sub of (nl.list||[])){ for(const it of (sub.list||[])){ nlerr.push({sub:sub.name,obj1:it.obj1,obj2:it.obj2,err:it.errData}); } } }
return JSON.stringify({chips:out,netlistErrors:nlerr});
