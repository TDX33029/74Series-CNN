import json, math

D = json.load(open('s10_allpins_after.json', encoding='utf-8'))
by = {c['d']: c for c in D}

# ---------- shapes ----------
def th_pads(des):
    """front TH pads in board coords (already placed)"""
    return [(p['x'], p['y'], p['pad']) for p in by[des]['pins']]

def q_pads(x, y, rot=90):
    """SOT-23 Q; rot0 pads at (+39.33,-37.39)(+39.33,+37.41)(-39.37,0) size 39.4x25.6"""
    if rot == 90:
        return [(x+37.39, y+39.33, 25.6, 39.4), (x-37.41, y+39.33, 25.6, 39.4), (x, y-39.37, 25.6, 39.4)]
    return [(x+39.33, y-37.39, 39.4, 25.6), (x+39.33, y+37.41, 39.4, 25.6), (x-39.37, y, 39.4, 25.6)]

def r_pads(x, y, rot=0):
    if rot == 90:
        return [(x, y-17.05, 21.3, 22.3), (x, y+17.06, 21.3, 22.3)]
    return [(x-17.05, y, 22.3, 21.3), (x+17.06, y, 22.3, 21.3)]

def led_pads(x, y):
    return [(x-50, y, 55.1, 55.1), (x+50, y, 55.1, 55.1)]

def dist_rect(a, b):
    dx = max(abs(a[0]-b[0]) - (a[2]+b[2])/2, 0.0)
    dy = max(abs(a[1]-b[1]) - (a[3]+b[3])/2, 0.0)
    return math.hypot(dx, dy)

# ---------- LED list ----------
POWER = ['LEDP1']
CONTROL = sorted(['LED_SHIFT_EN','LED_ACC_MR_N','LED_SAT_FLAG','LED_S34_C0','LED_S34_C1',
                  'LED_ACCSUM_C0','LED_ACCSUM_C1','LED_ACC15'])
DATA = sorted(['LED_A2_D0','LED_A2_D1','LED_A2_D2','LED_PSUM0','LED_PSUM1','LED_PSUM2','LED_PSUM3',
               'LED_PSUM4','LED_PSUM5','LED_PSUM6','LED_PSUM7','LED_PSUM_C0'])
LED_X = 3847.0
PITCH = 121.0
GGAP = 70.0
BOT = -3146.0

def led_layout():
    out = []
    y = BOT
    for d in POWER: out.append((d, LED_X, y))
    y = y + 182.0
    for i, d in enumerate(CONTROL):
        out.append((d, LED_X, y + i*PITCH))
    y = y + (len(CONTROL)-1)*PITCH + GGAP
    for i, d in enumerate(DATA):
        out.append((d, LED_X, y + i*PITCH))
    return out

if __name__ == '__main__':
    L = led_layout()
    print('LED count', len(L))
    print('power', L[0][0], L[0][2])
    print('control', L[1][0], L[1][2], '->', L[8][0], L[8][2])
    print('data', L[9][0], L[9][2], '->', L[-1][0], L[-1][2])
    # boundary gaps
    for i in range(len(L)-1):
        print('   %-14s %8.1f -> %-14s %8.1f  d=%.1f'%(L[i][0],L[i][2],L[i+1][0],L[i+1][2],L[i][2]-L[i+1][2]))
