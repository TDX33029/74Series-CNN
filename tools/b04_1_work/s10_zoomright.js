const TARGET='57b3a17d097a9dc8';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const r = await eda.dmt_EditorControl.zoomToRegion(3300, 3937, 0, -3228);
return JSON.stringify({r});
