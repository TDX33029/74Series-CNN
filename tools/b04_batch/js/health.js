const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
return JSON.stringify({ok:true, uuid:(doc&&doc.uuid)||null, type:(doc&&doc.documentType)||null});
