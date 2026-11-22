"""Local clearance checker + grid path planner for B01 signal rework.
Reads a fresh `pcb dump --include-copper` JSON. Units mil, y-up.
"""
import json, math, heapq

CLEAR = 5.98        # copper clearance (pad/any) from live rules
T2T   = 4.02        # track-track clearance is smaller; use CLEAR conservatively
W     = 10.0        # signal track width
VIA_D = 24.0
VIA_H = 12.0
EDGE  = 10.0
COPPER = [1, 2, 15, 16, 17, 18]

class Board:
    def __init__(self, path):
        d = json.load(open(path))
        self.d = d
        self.tracks = {L: [] for L in COPPER}
        self.pads = {L: [] for L in COPPER}
        self.vias = []
        for t in d["copper"]["lines"]:
            if t["layer"] in self.tracks:
                self.tracks[t["layer"]].append(t)
        for v in d["copper"]["vias"]:
            self.vias.append(v)
        for c in d["components"]:
            for p in c.get("pads", []):
                layer = p["layer"]
                layers = COPPER if layer == 12 else ([layer] if layer in self.pads else [])
                for L in layers:
                    self.pads[L].append((c["designator"], p, L))
        bb = d["outline"]["bbox"]
        self.bb = (bb["minX"], bb["minY"], bb["maxX"], bb["maxY"])

    # ---- geometry primitives ----
    @staticmethod
    def _seg_pt_dist(ax, ay, bx, by, px, py):
        dx, dy = bx-ax, by-ay
        l2 = dx*dx+dy*dy
        if l2 == 0: return math.hypot(px-ax, py-ay)
        t = max(0.0, min(1.0, ((px-ax)*dx+(py-ay)*dy)/l2))
        return math.hypot(px-(ax+t*dx), py-(ay+t*dy))

    @staticmethod
    def _seg_seg_dist(ax, ay, bx, by, cx, cy, dx_, dy_):
        # distance between two segments (min of endpoint-to-segment, plus crossing=0)
        def ccw(x1,y1,x2,y2,x3,y3): return (x3-x1)*(y2-y1)-(y3-y1)*(x2-x1)
        d1=ccw(ax,ay,bx,by,cx,cy); d2=ccw(ax,ay,bx,by,dx_,dy_)
        d3=ccw(cx,cy,dx_,dy_,ax,ay); d4=ccw(cx,cy,dx_,dy_,bx,by)
        if ((d1>0 and d2<0) or (d1<0 and d2>0)) and ((d3>0 and d4<0) or (d3<0 and d4>0)):
            return 0.0
        return min(Board._seg_pt_dist(ax,ay,bx,by,cx,cy),
                   Board._seg_pt_dist(ax,ay,bx,by,dx_,dy_),
                   Board._seg_pt_dist(cx,cy,dx_,dy_,ax,ay),
                   Board._seg_pt_dist(cx,cy,dx_,dy_,bx,by))

    @staticmethod
    def _pad_bbox(p):
        hw = p.get("width", 0)/2 + 1; hh = p.get("height", 0)/2 + 1
        return (p["x"]-hw, p["y"]-hh, p["x"]+hw, p["y"]+hh)

    @staticmethod
    def _pad_approx_r(p):
        shape = p.get("shape") or []
        if shape and shape[0] in ("ELLIPSE", "OVAL"):
            return max(p.get("width",0), p.get("height",0))/2
        if shape and shape[0] == "RECT":
            return math.hypot(p.get("width",0)/2, p.get("height",0)/2)
        return max(p.get("width",0), p.get("height",0))/2

    def _bbox_overlap(self, ax,ay,bx,by, box, margin):
        return not (max(ax,bx)+margin < box[0] or min(ax,bx)-margin > box[2] or
                    max(ay,by)+margin < box[1] or min(ay,by)-margin > box[3])

    def seg_clearance(self, net, layer, x1,y1,x2,y2, width=W, ignore_own=True):
        """Return (ok, min_clearance, worst_desc). Obstacles = other-net copper on `layer` plus all-layer vias."""
        need = width/2 + CLEAR
        worst = (1e9, "")
        # board edge
        bb = self.bb
        for (px,py) in [(x1,y1),(x2,y2)]:
            if px-need<bb[0]+EDGE or px+need>bb[2]-EDGE or py-need<bb[1]+EDGE or py+need>bb[3]-EDGE:
                return (False, -1, "board edge")
        # tracks on layer
        for t in self.tracks[layer]:
            if ignore_own and t.get("net")==net: continue
            if not self._bbox_overlap(x1,y1,x2,y2,
                    (min(t["startX"],t["endX"])-t["lineWidth"]/2, min(t["startY"],t["endY"])-t["lineWidth"]/2,
                     max(t["startX"],t["endX"])+t["lineWidth"]/2, max(t["startY"],t["endY"])+t["lineWidth"]/2), need+2): continue
            d = self._seg_seg_dist(x1,y1,x2,y2,t["startX"],t["startY"],t["endX"],t["endY"]) - t["lineWidth"]/2
            if d < worst[0]: worst=(d, "track %s" % t.get("net"))
        # vias (all layers)
        for v in self.vias:
            if ignore_own and v.get("net")==net: continue
            if not self._bbox_overlap(x1,y1,x2,y2,
                    (v["x"]-v["diameter"]/2,v["y"]-v["diameter"]/2,v["x"]+v["diameter"]/2,v["y"]+v["diameter"]/2), need+2): continue
            d = self._seg_pt_dist(x1,y1,x2,y2,v["x"],v["y"]) - v["diameter"]/2
            if d < worst[0]: worst=(d, "via %s" % v.get("net"))
        # pads on layer (TH pads replicated to every layer)
        for ref,p,L in self.pads[layer]:
            if ignore_own and p.get("net")==net: continue
            bx = self._pad_bbox(p)
            if not self._bbox_overlap(x1,y1,x2,y2,bx,need+2): continue
            shape = p.get("shape") or []
            if shape and shape[0] == "RECT":
                # sample segment
                n = max(2, int(math.hypot(x2-x1,y2-y1)/2)+1)
                best = 1e9
                for i in range(n+1):
                    u=i/n; px=x1+u*(x2-x1); py=y1+u*(y2-y1)
                    dx=max(bx[0]-px,0,px-bx[2]); dy=max(bx[1]-py,0,py-bx[3])
                    best=min(best, math.hypot(dx,dy))
                d = best
            else:
                d = self._seg_pt_dist(x1,y1,x2,y2,p["x"],p["y"]) - self._pad_approx_r(p)
            if d < worst[0]: worst=(d, "pad %s.%s(%s)" % (ref,p["padNumber"],p.get("net")))
        return (worst[0] >= need-0.01, worst[0], worst[1])

    def via_clearance(self, net, x, y, diameter=VIA_D, hole=VIA_H):
        """Check a new via against all other-net copper on all layers."""
        need = diameter/2 + CLEAR
        # board edge
        bb=self.bb
        if x-need<bb[0]+EDGE or x+need>bb[2]-EDGE or y-need<bb[1]+EDGE or y+need>bb[3]-EDGE:
            return (False,-1,"board edge")
        worst=(1e9,"")
        for L in COPPER:
            for t in self.tracks[L]:
                if t.get("net")==net: continue
                if not self._bbox_overlap(x,y,x,y,
                   (min(t["startX"],t["endX"])-t["lineWidth"]/2, min(t["startY"],t["endY"])-t["lineWidth"]/2,
                    max(t["startX"],t["endX"])+t["lineWidth"]/2, max(t["startY"],t["endY"])+t["lineWidth"]/2), need+2): continue
                d=self._seg_pt_dist(t["startX"],t["startY"],t["endX"],t["endY"],x,y)-t["lineWidth"]/2
                if d<worst[0]: worst=(d,"track L%s %s"%(L,t.get("net")))
            for ref,p,_ in self.pads[L]:
                if p.get("net")==net: continue
                shape=p.get("shape") or []
                bx=self._pad_bbox(p)
                if not self._bbox_overlap(x,y,x,y,bx,need+2): continue
                if shape and shape[0]=="RECT":
                    dx=max(bx[0]-x,0,x-bx[2]); dy=max(bx[1]-y,0,y-bx[3]); d=math.hypot(dx,dy)
                else:
                    d=math.hypot(x-p["x"],y-p["y"])-self._pad_approx_r(p)
                if d<worst[0]: worst=(d,"pad %s.%s(%s) L%s"%(ref,p["padNumber"],p.get("net"),L))
        for v in self.vias:
            if v.get("net")==net: continue
            d=math.hypot(x-v["x"],y-v["y"])-v["diameter"]/2
            if d<worst[0]: worst=(d,"via %s"%v.get("net"))
        return (worst[0]>=need-0.01, worst[0], worst[1])

    def point_ok(self, net, layer, x,y,width=W):
        # tiny zero-length probe
        return self.seg_clearance(net,layer,x,y,x,y,width)


def plan_path(board, net, layer, start, goal, step=10, max_iter=120000, region=None, extra_goals=()):
    """Grid A* (8-dir, 45-degree only) on one layer; returns list of waypoints or None.
    region = (minx,miny,maxx,maxy) search box (optional).
    extra_goals = additional (x,y) waypoints that path must hit in order (simple staging).
    """
    if region is None:
        bb=board.bb
        region=(min(start[0],goal[0])-400, min(start[1],goal[1])-400,
                max(start[0],goal[0])+400, max(start[1],goal[1])+400)
    minx,miny,maxx,maxy=region
    # snap to grid
    def snap(v): return round(v/step)*step
    sx,sy=snap(start[0]),snap(start[1]); gx,gy=snap(goal[0]),snap(goal[1])
    nx=int((maxx-minx)/step)+1; ny=int((maxy-miny)/step)+1
    def idx(x,y): return int(round((x-minx)/step)) + int(round((y-miny)/step))*nx
    def xy(i): return (minx+(i%nx)*step, miny+(i//nx)*step)
    cost={}; parent={}; openh=[]
    h0=math.hypot(gx-sx,gy-sy)/step
    heapq.heappush(openh,(h0,0.0,idx(sx,sy)))
    cost[idx(sx,sy)]=0.0
    dirs=[(step,0,1),(-step,0,1),(0,step,1),(0,-step,1),
          (step,step,1.4142),(step,-step,1.4142),(-step,step,1.4142),(-step,-step,1.4142)]
    best_node=None; best_h=h0
    n=0
    while openh and n<max_iter:
        f,g,cur=heapq.heappop(openh)
        if g>cost.get(cur,1e18)+1e-6: continue
        cx,cy=xy(cur)
        if abs(cx-gx)<step*0.75 and abs(cy-gy)<step*0.75:
            best_node=cur; break
        h=math.hypot(gx-cx,gy-cy)/step
        if h<best_h: best_h=h; best_node=cur
        for dx,dy,w in dirs:
            px,py=cx+dx,cy+dy
            if px<minx or px>maxx or py<miny or py>maxy: continue
            ni=idx(px,py)
            if not board.seg_clearance(net,layer,cx,cy,px,py,W)[0]: continue
            ng=g+w
            if ng<cost.get(ni,1e18)-1e-6:
                cost[ni]=ng; parent[ni]=cur
                heapq.heappush(openh,(ng+math.hypot(gx-px,gy-py)/step,ng,ni))
        n+=1
    if best_node is None: return None
    # reconstruct
    path=[]; cur=best_node
    while cur in parent:
        path.append(xy(cur)); cur=parent[cur]
    path.append(start)
    path.reverse()
    path.append(goal)
    return simplify_path(board, net, layer, path)


def simplify_path(board, net, layer, path, width=W):
    """Greedily string-pull: drop intermediate points when the direct hop is clear."""
    if len(path) <= 2: return path
    out=[path[0]]; i=1
    while i < len(path):
        j=len(path)-1
        while j > i:
            a=out[-1]; c=path[j]
            if board.seg_clearance(net,layer,a[0],a[1],c[0],c[1],width)[0]:
                break
            j-=1
        if j==i:
            # keep only if the single hop is clear (should be, came from A*)
            if not board.seg_clearance(net,layer,out[-1][0],out[-1][1],path[i][0],path[i][1],width)[0]:
                return None
            out.append(path[i]); i+=1
        else:
            out.append(path[j]); i=j+1
    return out
