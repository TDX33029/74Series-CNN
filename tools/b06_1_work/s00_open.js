const prj = await eda.dmt_Project.openProject('86c1d8c59be2462ebb49fab075a5c297');
const r = await eda.dmt_EditorControl.openDocument('1065a48992fe514e');
await new Promise(res => setTimeout(res, 1200));
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
return { prj: !!prj, open: !!r, uuid: doc.uuid, name: doc.name, docType: doc.documentType };
