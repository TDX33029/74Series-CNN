import json
plan=json.load(open(r".work_conn_20261213/plan/plan_v18c.json",encoding="utf-8"))
by={e["net"]:e for e in plan}
vled=by["+VLED"]
old=vled["lines"][9]
assert old=={"Layer":0,"X1":12062.5,"Y1":-3762.5,"X2":12187.5,"Y2":-3637.5}, old
# West short detour on Layer0, via change to Layer1 at (12112.5,-3662.5), Layer1 stub to endpoint (12187.5,-3637.5) is diagonal 75/25 NOT 45 -> use two segs:
# L0: (12062.5,-3762.5)->NE diag25->(12087.5,-3737.5)->N75->(12087.5,-3662.5)  [corner diag-N =45 ok; diag start seg len 35.4: to via (12137.5,-3662.5): line eq..closest point end (12087.5,-3737.5) dist=90.1 ok; N seg x=12087.5: via dx=50 -> gap 50-7-5=38 ok]
# via at (12087.5,-3662.5)? BUT GND L0 seg192 (12062.5,-3662.5)->(12137.5,-3662.5) passes through that point! via_hole-track to GND L0 = 0 BAD.
# So via must be placed where NO other-net track on ANY layer within 6+6+ ... via pierces all: GND L0 seg192 along y=-3662.5 x 12062..12137 blocks via at y=-3662.5 in that x-range.
# Place via at (12087.5,-3687.5): L0 stub ends there; check GND L0 seg192 distance = 25 -> hole-track gap = 25-6-5=14 ok (>7). via-via: none near.
# L1: (12087.5,-3687.5)->NE diag25->(12112.5,-3662.5)->E25? endpoint is (12187.5,-3637.5): from (12112.5,-3662.5) NE diag75 -> (12187.5,-3587.5) overshoot y by 50. Instead: NE diag50 -> (12137.5,-3637.5) -> E50 -> (12187.5,-3637.5) endpoint ok. joints: diag-E 45 ok, E-(next seg10 N on L0? seg10 is L0 (12187.5,-3637.5)->(12187.5,-3612.5): chain breaks by layer (angle_check only counts same-layer joints) and board is continuous via... WAIT endpoint (12187.5,-3637.5) reached on L1, seg10 starts on L0: copper connects only via a via at that xy! vled vias include (12187.5,-3612.5) not -3637.5. Need via at (12187.5,-3637.5) too: check other layers at that xy: GND L5 seg177 ends (12087.5,-3637.5) not here; GND L3 seg? (12112.5,-3612.5) corner... distance from via-pt to GND L3 seg190 (x=12112.5,y -3437..-3612): nearest end (12112.5,-3612.5) dist=77 ok. GND L5 seg178 (12087.5,-3637.5)->(12112.5,-3612.5) end dist=75 ok. VLED own L1 seg11 (12187.5,-3612.5)->... via at same x 25 away from seg11 start endpoint: via is own net, fine (hole-track own-net exempt in EDA? same net no error).
# Also must check L1 stub vs GND L1 seg193 (12137.5,-3662.5)->(12237.5,-3662.5) y=-3662.5: our L1 NE diag (12087.5,-3687.5)->(12112.5,-3662.5) endpoint touches y=-3662.5 at x=12112.5; GND seg x-range starts 12137.5 -> closest point (12137.5,-3662.5) to our line: dist ~35.4 -> gap=35.4-3(GND half5? GND width10 half5)-3(VLED half5)=25 ok. E seg y=-3637.5: GND seg193 y=-3662.5 dy=25 -> gap 25-5-5=15 ok. NE diag50 (12112.5,-3662.5)->(12137.5,-3637.5) vs GND seg193: closest (12137.5,-3662.5) which is ON GND seg start... distance from that point to our diag line: line from (12112.5,-3662.5) dir(1,1): point offset (25,0): perp dist=25/1.414=17.68 -> gap=17.68-5-5=7.68 ok (>6). hole-track: 17.68-6-5=6.68 <7 FAIL? hole-track rule checked: cd-HR-half<7 -> cd<17 -> 17.68 ok passes (>=17). margin 0.68 thin but legal.
# And new L0 N seg (12087.5,-3737.5)->(12087.5,-3687.5) vs other L0? GND L0 seg192 y=-3662.5 x12062..12137: endpoint (12087.5,-3687.5) dy=25: track-track gap=25-5-5=15 ok.
newsegs=[
 {"Layer":0,"X1":12062.5,"Y1":-3762.5,"X2":12087.5,"Y2":-3737.5},
 {"Layer":0,"X1":12087.5,"Y1":-3737.5,"X2":12087.5,"Y2":-3687.5},
 {"Layer":1,"X1":12087.5,"Y1":-3687.5,"X2":12112.5,"Y2":-3662.5},
 {"Layer":1,"X1":12112.5,"Y1":-3662.5,"X2":12137.5,"Y2":-3637.5},
 {"Layer":1,"X1":12137.5,"Y1":-3637.5,"X2":12187.5,"Y2":-3637.5},
]
vled["lines"][9:10]=newsegs
vled["vias"]+= [[12087.5,-3687.5],[12187.5,-3637.5]]
json.dump(plan,open(r".work_conn_20261213/plan/plan_final_v18.json","w",encoding="utf-8"))
print("saved")
