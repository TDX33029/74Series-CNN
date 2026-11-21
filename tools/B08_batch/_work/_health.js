
const pi = await eda.dmt_Project.getCurrentProjectInfo();
const di = await eda.dmt_SelectControl.getCurrentDocumentInfo();
return JSON.stringify({ok:true, edaAlive:true, projectUuid:(pi&&pi.uuid)||null, docUuid:(di&&di.uuid)||null, docType:(di&&di.documentType)||null});
