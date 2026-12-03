#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Watchdog for the routing campaign.

Every cycle it:
  1) removes PID locks whose process died (so the scheduler re-dispatches),
  2) kills a router whose whole process tree has burned no CPU for STALL_S
     (a real hang; a long A* search keeps using CPU, so it is not mistaken
     for a hang), retries at most MAX_TRIES times per board,
  3) kills an EDA writer whose lock age exceeds MAX_APPLY_S (the board is
     re-ripped and re-applied later because no success marker was written),
  4) restarts campaign_sched2.py when it died and work remains,
  5) starts apply_queue.py when a verified plan is waiting and no EDA writer
     is running.

usage: watchdog.py [manifest.json]
"""
import json, os, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
MAN_PATH = 'work/campaign_manifest.json'
STALL_S = int(os.environ.get('WATCHDOG_STALL_S', '600'))  # CPU static -> hung
MAX_TRIES = 3
MAX_APPLY_S = 3600     # one EDA write may not hold the lock longer than 1 h
POLL = 45
N_WORKERS = 12
TSEC = 3000
PY = sys.executable


def log(s):
    print(f'[{time.strftime("%H:%M:%S")}] {s}', flush=True)


def snapshot():
    """One PowerShell call: pid, ppid and CPU seconds for every python.exe."""
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | "
          "ForEach-Object { \"$($_.ProcessId)|$($_.ParentProcessId)|"
          "$([math]::Round(($_.KernelModeTime+$_.UserModeTime)/1e7,1))|$($_.CommandLine)\" }")
    try:
        r = subprocess.run(['powershell', '-NoProfile', '-Command', ps],
                           capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=40)
    except Exception:
        return None
    out = {}
    for line in (r.stdout or '').splitlines():
        parts = line.split('|', 3)
        if len(parts) == 4 and parts[0].isdigit():
            out[int(parts[0])] = (int(parts[1]), float(parts[2]), parts[3])
    return out


def tree_cpu(procs, pid):
    c = procs.get(pid, (0, 0.0, ''))[1]
    for q, rec in procs.items():
        if rec[0] == pid:
            c += rec[1]
    return c


def kill_tree(pid):
    subprocess.run(['taskkill', '/PID', str(pid), '/T', '/F'],
                   capture_output=True)


def kill_one(pid):
    """Kill one process, never its children (the scheduler's routers must live)."""
    subprocess.run(['taskkill', '/PID', str(pid), '/F'],
                   capture_output=True)


def cmdline_has(procs, token):
    """Whether any python.exe command line contains token (no extra probe)."""
    return any(token in rec[2] for rec in procs.values())


def apply_eligible(man):
    for b in man:
        d = b['outdir']
        pf = os.path.join(d, 'plan_final.json')
        if os.path.exists(os.path.join(d, 'applied_ok.json')) or not os.path.exists(pf):
            continue
        v = os.path.join(d, 'plan_final_verify.json')
        if not os.path.exists(v) or os.path.getmtime(v) < os.path.getmtime(pf):
            subprocess.run([PY, '.work_b04r_route_20261202/scripts/verify_plan.py',
                            '--dump', b['dump'], '--plan', pf, '--out', v],
                           capture_output=True)
        try:
            if len(json.load(open(v, encoding='utf-8')).get('errors') or []) == 0:
                return True
        except Exception:
            continue
    return False


def main():
    man_path = sys.argv[1] if len(sys.argv) > 1 else MAN_PATH
    man = json.load(open(man_path, encoding='utf-8'))
    state = {}          # pid -> (last_cpu, last_change_ts)
    sched_state = None  # (cpu, ts) for the scheduler stall check
    kills = {}
    log(f'watchdog up: {len(man)} boards, stall {STALL_S}s, poll {POLL}s')
    while True:
        time.sleep(POLL)
        procs = snapshot()
        if procs is None:
            log('snapshot timeout, skip cycle')
            continue
        # 1+2) routers
        for b in man:
            lp = os.path.join(b['outdir'], 'routing.lock')
            if not os.path.exists(lp):
                continue
            try:
                pid = int(open(lp).read().strip())
            except Exception:
                os.remove(lp)
                continue
            # A router launched seconds ago may be missing from this snapshot;
            # never release a lock younger than 90 s or the scheduler would
            # double-dispatch the same board.
            if time.time() - os.path.getmtime(lp) < 90:
                continue
            if pid not in procs or 'route_board.py' not in procs[pid][2]:
                log(f'{b["pcb_name"]}: lock pid {pid} not a live router -> release for retry')
                os.remove(lp)
                continue
            cpu = tree_cpu(procs, pid)
            now = time.time()
            prev = state.get(pid)
            if prev is None or abs(cpu - prev[0]) > 0.5:
                state[pid] = (cpu, now)
                continue
            if now - prev[1] < STALL_S:
                continue
            n = kills.get(b['pcb_name'], 0) + 1
            kills[b['pcb_name']] = n
            if n > MAX_TRIES:
                log(f'{b["pcb_name"]}: hung {n}x, giving up (marker written)')
                json.dump({'pid': pid, 'cpu': cpu, 'tries': n},
                          open(os.path.join(b['outdir'], 'watchdog_giveup.json'), 'w'))
                kill_tree(pid)
                os.remove(lp)
                continue
            log(f'{b["pcb_name"]}: tree CPU static {STALL_S}s -> kill & retry ({n}/{MAX_TRIES})')
            kill_tree(pid)
            if os.path.exists(lp):
                os.remove(lp)
            state.pop(pid, None)
        # 3) EDA writer lock
        r = subprocess.run([PY, os.path.join(BASE, 'edalock.py'), 'status'],
                           capture_output=True, text=True, encoding='utf-8',
                           errors='replace')
        st = (r.stdout or '').strip()
        if st.startswith('held'):
            try:
                pid = int(st.split('pid=')[1].split()[0])
                age = int(st.split('age=')[1].rstrip('s'))
            except Exception:
                pid, age = 0, 0
            if pid and age > MAX_APPLY_S:
                log(f'EDA writer pid {pid} held lock {age}s -> kill (re-apply later)')
                kill_tree(pid)
        # 4) scheduler
        sp = 'work/sched.pid'
        alive = False
        if os.path.exists(sp):
            try:
                spid0 = int(open(sp).read().strip())
                alive = spid0 in procs and 'campaign_sched2' in procs[spid0][2]
            except Exception:
                alive = False
        # scheduler that is alive but has burned no CPU for STALL_S is hung on
        # a dead pipe reader (GBK output decoded as UTF-8); kill only the
        # scheduler itself -- its route_board children must keep running.
        if alive:
            try:
                spid = int(open(sp).read().strip())
                cpu = procs.get(spid, (0, 0.0, ''))[1]
                if sched_state is None or abs(cpu - sched_state[0]) > 0.5:
                    sched_state = (cpu, time.time())
                elif time.time() - sched_state[1] > STALL_S:
                    rem = [b for b in man
                           if not os.path.exists(os.path.join(b['outdir'], 'plan_final.json'))
                           and not os.path.exists(os.path.join(b['outdir'], 'watchdog_giveup.json'))]
                    if rem:
                        log(f'scheduler pid {spid} CPU static {STALL_S}s -> restart ({len(rem)} left)')
                        kill_one(spid)
                        alive = False
                        sched_state = None
            except Exception:
                pass
        if not alive:
            remaining = [b for b in man
                         if not os.path.exists(os.path.join(b['outdir'], 'plan_final.json'))
                         and not os.path.exists(os.path.join(b['outdir'], 'watchdog_giveup.json'))]
            if remaining:
                log(f'scheduler down, {len(remaining)} boards left -> restart')
                logf = open('work/campaign6.log', 'a', encoding='utf-8')
                p = subprocess.Popen([PY, '-u', 'work/campaign_sched2.py', man_path,
                                      str(N_WORKERS), '--time', str(TSEC)],
                                     stdout=logf, stderr=subprocess.STDOUT)
                open(sp, 'w').write(str(p.pid))
        # 5) apply queue
        if not st.startswith('held') and not cmdline_has(procs, 'apply_queue') \
                and apply_eligible(man):
            log('verified plan waiting -> start apply_queue')
            logf = open('work/apply_queue.log', 'a', encoding='utf-8')
            subprocess.Popen([PY, '-u', 'work/apply_queue.py', man_path],
                             stdout=logf, stderr=subprocess.STDOUT)


if __name__ == '__main__':
    main()
