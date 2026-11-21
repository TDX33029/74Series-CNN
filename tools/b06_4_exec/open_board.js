const TARGET='8b2be0a7c5d0d05d';
await eda.dmt_Document.openDocument(TARGET);
await new Promise(r=>setTimeout(r,3000));
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
return JSON.stringify({current: doc ? doc.uuid : null, match: doc && doc.uuid === TARGET});
