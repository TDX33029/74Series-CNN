const TARGET = '8b2be0a7c5d0d05d';
try {
  await eda.dmt_Project.openProject('86c1d8c59be2462ebb49fab075a5c297');
  var r1 = 'openProject ok';
} catch(e) { var r1 = 'openProject err: ' + e; }
try {
  await eda.dmt_EditorControl.openDocument(TARGET);
  await new Promise(res => setTimeout(res, 3000));
} catch(e) { var r2 = 'openDocument err: ' + e; }
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
return JSON.stringify({r1: r1, r2: r2 || 'openDocument ok', uuid: doc.uuid, docType: doc.documentType, match: doc.uuid === TARGET});
