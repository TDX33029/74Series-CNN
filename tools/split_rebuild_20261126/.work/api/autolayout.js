const bs = await eda.dmt_Board.getAllBoardsInfo();
const b = bs.find(x=>x.name==="B04A-3_CONV1");
const pages = await eda.dmt_Schematic.getAllSchematicPagesInfo();
const pg = (pages||[]).find(x=>x.parentSchematicUuid===b.schematic.uuid);
await eda.dmt_EditorControl.openDocument(pg.uuid);
const comps = await eda.sch_PrimitiveComponent.getAll();
const before = (comps||[]).map(c=>({d:c.getState_Designator(),x:Math.round(c.getState_X()),y:Math.round(c.getState_Y())}));
const types = {};
for(const c of comps||[]){
  const d = c.getState_Designator()||"";
  if(d.startsWith("R")) types[d]='resistor';
  else if(d.startsWith("Q")) types[d]='triode';
  else if(d.startsWith("LED")) types[d]='diode';
  else if(d.startsWith("J")) types[d]='otherDevice';
  else types[d]='chip';
}
let r=null, err=null;
try{ r = await eda.sch_Document.autoLayout({designatorDeviceTypeMap:types}); }catch(e){ err=String(e); }
const after = (await eda.sch_PrimitiveComponent.getAll()||[]).map(c=>({d:c.getState_Designator(),x:Math.round(c.getState_X()),y:Math.round(c.getState_Y())}));
const xs=after.map(a=>a.x), ys=after.map(a=>a.y);
return {ok:!!r, err:err, n:after.length,
  beforeRange:[Math.min(...before.map(v=>v.x)),Math.max(...before.map(v=>v.x)),Math.min(...before.map(v=>v.y)),Math.max(...before.map(v=>v.y))],
  afterRange:[Math.min(...xs),Math.max(...xs),Math.min(...ys),Math.max(...ys)]};
