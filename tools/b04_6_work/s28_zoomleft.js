const TARGET='8895b32d49c2124b';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const r = await eda.dmt_EditorControl.zoomToRegion(-150, 1000, 150, -3228);
return JSON.stringify({r});
