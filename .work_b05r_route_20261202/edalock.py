#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Single-writer lock for EasyEDA.

Only ONE process may drive EasyEDA at a time (writes and document switches
included).  Every EDA-touching script must wrap its work in `with eda_lock():`
or go through `edalock.py run -- <easyeda args>`.

usage:
  python edalock.py run -- easyeda pcb save --doc ... 
  python edalock.py status
"""
import os, subprocess, sys, time, errno

BASE = os.path.dirname(os.path.abspath(__file__))
LOCK = os.path.join(BASE, 'eda.lock')
STALE = 900          # seconds without heartbeat -> considered abandoned
HEARTBEAT = 30


def _alive(pid):
    """Is pid a live process?

    tasklist prints GBK on a Chinese Windows, and this interpreter decodes
    pipes as UTF-8, so text=True made every check fail (stdout=None) and the
    lock was treated as abandoned even while its holder was writing the board
    (B05A-2 redump stole the lock from a running apply).  Work with bytes and
    never let a decode error answer this question.
    """
    try:
        r = subprocess.run(['tasklist', '/fi', f'PID eq {pid}'],
                           capture_output=True, timeout=30)
        return str(pid).encode() in (r.stdout or b'')
    except Exception:
        return True


def _read():
    try:
        with open(LOCK, encoding='utf-8') as f:
            parts = f.read().split()
        return int(parts[0]), float(parts[1])
    except Exception:
        return None, None


def acquire(timeout=3600, tag=''):
    t0 = time.time()
    while True:
        try:
            fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, f'{os.getpid()} {time.time()} {tag}'.encode())
            os.close(fd)
            return True
        except OSError as e:
            if e.errno != errno.EEXIST:
                raise
        pid, ts = _read()
        if pid is None:
            time.sleep(2)
            continue
        # a file younger than 10 s may belong to a holder that has just
        # written it and not yet been seen by tasklist
        young = time.time() - ts < 10
        if (not young and not _alive(pid)) or time.time() - ts > 4 * STALE:
            try:
                os.remove(LOCK)
                print(f'[edalock] removed stale lock pid={pid}', flush=True)
            except OSError:
                pass
            continue
        if time.time() - t0 > timeout:
            raise RuntimeError(f'EDA lock held by pid={pid} for too long')
        time.sleep(3)


def heartbeat():
    """refresh the lock timestamp (call from long-running holders)"""
    try:
        with open(LOCK, 'w', encoding='utf-8') as f:
            f.write(f'{os.getpid()} {time.time()} hb')
    except Exception:
        pass


def release():
    pid, _ = _read()
    if pid == os.getpid():
        try:
            os.remove(LOCK)
        except OSError:
            pass


class eda_lock:
    def __init__(self, timeout=3600, tag=''):
        self.timeout = timeout
        self.tag = tag

    def __enter__(self):
        acquire(self.timeout, self.tag)
        return self

    def __exit__(self, *a):
        release()
        return False


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    if sys.argv[1] == 'status':
        pid, ts = _read()
        print('free' if pid is None else f'held by pid={pid} age={time.time()-ts:.0f}s')
        return 0
    if sys.argv[1] == 'run':
        args = sys.argv[2:]
        if args and args[0] == '--':
            args = args[1:]
        with eda_lock(tag='cli'):
            env = dict(os.environ, MSYS_NO_PATHCONV='1')
            return subprocess.run(['easyeda'] + args, env=env).returncode
    print('unknown command')
    return 2


if __name__ == '__main__':
    sys.exit(main())
