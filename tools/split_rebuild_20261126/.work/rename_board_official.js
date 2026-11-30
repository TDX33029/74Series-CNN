const r=await eda.dmt_Board.modifyBoardName('Board2','B05A-1_POOL1');
await new Promise(x=>setTimeout(x,800));
const a=await eda.dmt_Board.getBoardInfo('B05A-1_POOL1');
const b=await eda.dmt_Board.getBoardInfo('Board2');
return JSON.stringify({r, new:a&&a.name, old:b&&b.name});
