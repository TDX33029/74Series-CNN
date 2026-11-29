const bs = await eda.dmt_Board.getAllBoardsInfo();
const b = bs.find(x=>x.name==="B04A-3_CONV1");
const pages = await eda.dmt_Schematic.getAllSchematicPagesInfo();
const pg = (pages||[]).find(x=>x.parentSchematicUuid===b.schematic.uuid);
await eda.dmt_EditorControl.openDocument(pg.uuid);
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
const comps = await eda.sch_PrimitiveComponent.getAll();
return {
  page: pg.name, docType: doc && doc.documentType,
  compCount: (comps||[]).length,
  comps: (comps||[]).slice(0,12).map(c=>({
    d: c.getState_Designator ? c.getState_Designator() : null,
    x: c.getState_X ? Math.round(c.getState_X()) : null,
    y: c.getState_Y ? Math.round(c.getState_Y()) : null,
    id: c.getState_PrimitiveId ? c.getState_PrimitiveId() : null
  }))
};
