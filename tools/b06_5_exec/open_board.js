const TARGET='8f37d401e8303546';
let r1='skip', r2='skip';
try {
  await eda.dmt_Project.openProject('86c1d8c59be2462ebb49fab075a5c297');
  r1='openProject ok';
} catch(e) { r1='openProject err: '+e; }
try {
  await eda.dmt_EditorControl.openDocument(TARGET);
  await new Promise(res=>setTimeout(res,3000));
  r2='openDocument ok';
} catch(e) { r2='openDocument err: '+e; }
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
return JSON.stringify({r1:r1, r2:r2, uuid: doc? doc.uuid : null, docType: doc? doc.documentType : null, match: doc && doc.uuid===TARGET});
