#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Resolve the live EasyEDA connector window id (changes on every reconnect).

Two JLCEDA windows can be connected at the same time (mine and the user's
BM1746N1).  `windows[0]` is arbitrary, so the id is resolved by project
identity in work/mywin.py, which never returns the user's window.
"""
import os, sys

_here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(_here, '..', 'work'))


def live_window(project_uuid=None):
    from mywin import my_window
    return my_window(project_uuid)


if __name__ == '__main__':
    print(live_window(sys.argv[1] if len(sys.argv) > 1 else None))
