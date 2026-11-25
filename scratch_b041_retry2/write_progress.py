import json, os
p=r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch/applied/B04-1_CONV1/B04-1_CONV1_ROUTE_PROGRESS.jsonl'
events=[
 {"ts":"2026-11-25T10:53:36Z","event":"baseline_dump","file":"_retry_before.json","sha256":"44752255440b1fa86a14b7deb76b7544a4064143c46250902d0fcac16d8de68b","copperLines":2080,"copperVias":73,"components":116,"signalUnconnected":26,"clearance":0},
 {"ts":"2026-11-25T11:09:00Z","event":"baseline_drc_recheck","file":"retry2/_baseline_drc.json","counts":{"Connection Error":199},"signalUnconnected":26,"clearance":0},
 {"ts":"2026-11-25T11:20:00Z","event":"plan_batch1_DATA7","plan":"retry2/plan_data7.json","nets":["DATA7"],"applied":True,"reconciled":True,"linesCreated":14,"viasCreated":1,"note":"5mil-end-margin replan: 6mil track, 30mil edge inset, dropping y=-13.35 route that caused the previous 3 Board Outline violations"},
 {"ts":"2026-11-25T11:24:00Z","event":"drc_after_DATA7","file":"retry2/_drc_after_data7.json","signalUnconnected":24,"clearance":0},
 {"ts":"2026-11-25T11:34:00Z","event":"plan_batchA","plan":"retry2/plan_batchA.json","nets":["DATA4","DATA5","DATA6"],"applied":True,"reconciled":True,"linesCreated":45,"viasCreated":1,"linesDeleted":2},
 {"ts":"2026-11-25T11:38:00Z","event":"drc_after_batchA","file":"retry2/_drc_after_batchA.json","signalUnconnected":18,"clearance":0},
 {"ts":"2026-11-25T11:48:00Z","event":"plan_batchB","plan":"retry2/plan_batchB.json","nets":["C1_REQ_QSTB","C1_REQ_START","DATA3"],"applied":True,"reconciled":True,"linesCreated":114,"viasCreated":5},
 {"ts":"2026-11-25T11:53:00Z","event":"drc_after_batchB","file":"retry2/_drc_after_batchB.json","signalUnconnected":8,"clearance":0},
 {"ts":"2026-11-25T12:02:00Z","event":"plan_DATA1","plan":"retry2/plan_data1.json","nets":["DATA1"],"applied":True,"reconciled":True,"linesCreated":43,"viasCreated":2,"method":"multi-start-layer A* (start pad on all copper layers) to break the sealed R4004.2 pocket"},
 {"ts":"2026-11-25T12:06:00Z","event":"drc_after_DATA1","file":"retry2/_drc_after_data1.json","signalUnconnected":4,"clearance":0},
 {"ts":"2026-11-25T12:15:00Z","event":"plan_ACC21_th_pads","plan":"retry2/plan_acc21_partial.json","nets":["C1_ACC21"],"applied":True,"reconciled":True,"linesCreated":14,"viasCreated":0,"note":"only 3 TH pads routed; R31034.2 is sealed by existing copper (7.0/7.8mil) and was left to the user"},
 {"ts":"2026-11-25T12:20:00Z","event":"drc_after_ACC21_partial","file":"retry2/_drc_after_acc21.json","signalUnconnected":2,"clearance":0},
 {"ts":"2026-11-25T12:53:00Z","event":"window_changed","oldWindow":"cd23f777-1963-46f2-8ad5-d8cf8e446a2d","newWindow":"82798c43-57a2-405b-922c-949f14824c55","cause":"connector reconnect (doc ready verified: 116 stable components)"},
 {"ts":"2026-11-25T13:05:00Z","event":"final_save_reload","saved":True,"reloaded":True,"window":"82798c43-57a2-405b-922c-949f14824c55"},
 {"ts":"2026-11-25T13:08:00Z","event":"final_dump","file":"B04-1_CONV1_final.json","copperLines":2307,"copperVias":82,"components":116,"signalUnconnected":2,"clearance":0},
 {"ts":"2026-11-25T13:09:00Z","event":"final_drc","file":"B04-1_CONV1_final_drc.json","counts":{"Connection Error":175},"signalUnconnected":2,"clearance":0,"fixedObjectsUnchanged":True}
]
with open(p,'a',encoding='utf-8') as fh:
    for e in events: fh.write(json.dumps(e,ensure_ascii=False)+'\n')
print('wrote',p,len(events),'events')
