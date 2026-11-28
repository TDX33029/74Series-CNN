#!/usr/bin/env python3
"""Resplit planner V2 entry point (2026-11-28).

The complete implementation lives in resplit_v2_impl.py next to this file.
It enforces the two hard constraints (component area <=50% of 8200 mm2 and
<=54 connector data pins), keeps strong-binding atoms (shared nets >=8)
together via union-find, and minimises board count then total cut size.

Run: python -I reconcile/resplit_planner.py [options]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from resplit_v2_impl import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
