import layout_model2 as L
BOARD_BOT=-3228.3465
TYPES = {
 'A': [('U7065',-500),('U7066',-1480),('U7112',-2460)],
 'B': [('U7081',-700),('U7082',-2080)],
 'C': [('U7071',-500),('U7072',-1480)],
 'D': [('U7083',-700),('U7084',-2080)],
 'E': [('U7103',-395),('U7104',-1175),('U7089',-1955),('U7090',-2735)],
 'F': [('U7093',-445),('U7094',-1225),('U7098',-2005),('U7099',-2785)],
 'G': [('U7068',-395),('U7069',-1175),('U7070',-1955),('U7073',-2735)],
 'H': [('U7074',-445),('U7075',-1225),('U7076',-2005)],
}
def pads(t,dy,flip=False):
    out=[]
    for d,y in TYPES[t]:
        if flip:
            k=L.KIND[d]; hx,hl,chx,chy,r=L.GEO[k]; n=L.NROW[k]
            for i in range(n):
                yy=y+dy-hl+i*100
                out.append((0-hx,yy,chx,chy,r))
                out.append((0+hx,yy, r,r,0.0) if i==n-1 else (0+hx,yy,chx,chy,r))
        else:
            out += L.pads_rot90(d,0.0,y+dy)
    return out
def hx(t): return L.GEO[L.KIND[TYPES[t][0][0]]][0]
def gap(t1,t2,d1,d2,target=10.,f1=False,f2=False):
    A=pads(t1,d1,f1); B=pads(t2,d2,f2); sh=hx(t1)+hx(t2)
    def clear(g): return min(L.dist(a,(b[0]+sh+g,b[1],b[2],b[3],b[4])) for a in A for b in B)
    lo,hi=20.,220.
    for _ in range(45):
        mid=(lo+hi)/2
        if clear(mid)>=target: hi=mid
        else: lo=mid
    return hi
if __name__=='__main__':
    pairs=[('A','B'),('B','C'),('C','D'),('D','E'),('E','F'),('F','G'),('G','H')]
    for a,b in pairs:
        r=[(d1,gap(a,b,d1,0)) for d1 in (0,25,50,75)]
        print(a,b,'dy1 variants:',[(d,round(g,1)) for d,g in r],
              'flip1',round(gap(a,b,0,0,10.,True,False),1),
              'flip2',round(gap(a,b,0,0,10.,False,True),1))
