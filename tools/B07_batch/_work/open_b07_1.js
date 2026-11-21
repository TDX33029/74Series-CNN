const PROJ='86c1d8c59be2462ebb49fab075a5c297';
const TARGET='d16eb9f60c215e55';
await eda.dmt_Project.openProject(PROJ);
const tab = await eda.dmt_EditorControl.openDocument(TARGET);
const di = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!di || di.uuid !== TARGET) return JSON.stringify({__error:'UUID MISMATCH', expected:TARGET, got:(di&&di.uuid)||null, docType:(di&&di.documentType)||null});
return JSON.stringify({ok:true, uuid:di.uuid, docType:di.documentType, tab:tab});
