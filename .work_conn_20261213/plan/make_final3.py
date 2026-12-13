import json
plan=json.load(open(r".work_conn_20261213/plan/plan_v18c.json",encoding="utf-8"))
by={e["net"]:e for e in plan}
vled=by["+VLED"]
old=vled["lines"][9]
assert old=={"Layer":0,"X1":12062.5,"Y1":-3762.5,"X2":12187.5,"Y2":-3637.5}, old
# west detour with 45-entry/exit chamfers: E125 from start, NE diag100, N50, NW diag100 back to endpoint (12187.5,-3512.5), N125 to (12187.5,-3637.5)?? recompute:
# start (12062.5,-3762.5) ->E125-> (12187.5,-3762.5) is the bad approach line itself (passes 17.7 from via) -> NO.
# instead: Start (12062.5,-3762.5) -> NE diag (dx=+100,dy=+100) -> (12162.5,-3662.5)
#   distance from GND via (12137.5,-3662.5) to this line: line passes through (12162.5,-3662.5) heading NE,
#   perpendicular distance from via = |cross|/L ; closest point likely start (12062.5,-3762.5): dist=128.9 ok.
# then E25 -> (12187.5,-3662.5) ; then N25 -> (12187.5,-3637.5) endpoint. Joints: diag-E = 45deg turn ok; E-N = 90deg BAD.
# So chamfer the E-N corner: (12162.5,-3662.5)->E12.5 ok? use: diag to (12175,-3649.5)?? must keep 45: diag end must satisfy dx=dy.
# Option: diag100 -> (12162.5,-3662.5); diag continues? then NW diag 50 -> (12112.5,-3612.5)? dx=-50 dy=+50 ok 45; then E75 -> (12187.5,-3612.5); then S25 -> endpoint (12187.5,-3637.5): E-S = 90 joint BAD.
# Use via-layer change trick: put the last stub on Layer1 with a via at corner (12187.5,-3612.5) exists already in vled vias!
# seg11 is Layer1 (12187.5,-3612.5)->(12187.5,-3387.5). So: diag100, E25 to via point (12187.5,-3662.5)?? via is at (12187.5,-3612.5).
# Simplest compliant: diag from start to (12187.5,-3637.5) directly: dx=125 dy=125 perfect 45deg single segment start->endpoint!
# distance from via (12137.5,-3662.5) to this line: line eq y-x = -3987.5... point: dx=75, dy=100 from start; cross=(75*125-100*125)/176.8 -> |9375-12500|/176.8=17.68 same! (line passes same corridor)
# Alternative: go SOUTH first then east then north-east long diag passing BELOW the via:
# start (12062.5,-3762.5) -> S50 -> (12062.5,-3812.5) -> E125 -> (12187.5,-3812.5)?? dy from start dy=-50 (south in -y? board y negative down? y increases upward toward 0; -3812 is further from 0 = south) -> NE diag100 -> (12287.5,-3712.5) -> NW diag75 -> (12212.5,-3637.5) -> W25 -> endpoint (12187.5,-3637.5).
# joints: S-E 90 BAD. chamfer corners: S50(leg50)->cut25 ok; E125->NE 45 ok; NE100->NW45 ok; NW75->W: NW then W is 45 ok. Only first corner needs chamfer:
# start->S25 (12062.5,-3787.5) -> diag SE 25 (12087.5,-3812.5) -> E100 -> (12187.5,-3812.5) -> NE diag100 -> (12287.5,-3712.5) -> NW diag75 -> (12212.5,-3637.5) -> W25 -> (12187.5,-3637.5)
# Check clearance to via (12137.5,-3662.5): nearest candidate segments: NE diag from (12187.5,-3812.5) to (12287.5,-3712.5): via is NW of it; closest endpoint (12187.5,-3812.5) dist=158 ok perpendicular ok.
# E segment y=-3812.5: via dy=150 ok. NW diag (12287.5,-3712.5)->(12212.5,-3637.5): via dist ~ sqrt(75^2+75^2)... closest endpoint (12212.5,-3637.5): dx=75 dy=25 dist=79 ok.
# But east x=12287 region: C202011 pads? cap pads near x~11777 (unreached list) and y -3373..-3575; our max y = -3612.5 (endpoint) segment NW top -3637.5; cap pad at (11777,-3575) far in x. GND L0 segs near?: check14 will tell.
newsegs=[
 {"Layer":0,"X1":12062.5,"Y1":-3762.5,"X2":12062.5,"Y2":-3787.5},
 {"Layer":0,"X1":12062.5,"Y1":-3787.5,"X2":12087.5,"Y2":-3812.5},
 {"Layer":0,"X1":12087.5,"Y1":-3812.5,"X2":12187.5,"Y2":-3812.5},
 {"Layer":0,"X1":12187.5,"Y1":-3812.5,"X2":12287.5,"Y2":-3712.5},
 {"Layer":0,"X1":12287.5,"Y1":-3712.5,"X2":12212.5,"Y2":-3637.5},
 {"Layer":0,"X1":12212.5,"Y1":-3637.5,"X2":12187.5,"Y2":-3637.5},
]
vled["lines"][9:10]=newsegs
json.dump(plan,open(r".work_conn_20261213/plan/plan_final_v18.json","w",encoding="utf-8"))
print("saved routed:",sum(1 for e in plan if not e["failed"]),"failed:",sum(1 for e in plan if e["failed"]))
