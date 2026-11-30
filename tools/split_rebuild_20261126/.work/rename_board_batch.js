
const it = {"old": "Board1", "new": "B06A-1_CONV2", "pcb": "98341d5a22a039f2", "pcb_new": "B06A-1_CONV2_PCB"};
const sleep = ms => new Promise(r => setTimeout(r, ms));
let b = null;
if (it.old !== it.new) {
  b = await eda.dmt_Board.modifyBoardName(it.old, it.new);
  await sleep(300);
}
const bi = await eda.dmt_Board.getBoardInfo(it.new);
const p = await eda.dmt_Pcb.modifyPcbName(it.pcb, it.pcb_new);
await sleep(300);
const pi = await eda.dmt_Pcb.getPcbInfo(it.pcb);
return JSON.stringify({old: it.old, new: it.new, pcb: it.pcb, pcb_new: it.pcb_new,
  board_ret: b, board_name: bi && bi.name,
  pcb_ret: p, pcb_name: pi && pi.name});
