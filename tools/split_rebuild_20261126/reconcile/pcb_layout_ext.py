import sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pcb_layout3 as L

# Reserve left 215 mil corridor for the vertical 2x32 header.
L.REG_X0 = 215
L.AVAIL_W = L.REG_X1 - L.REG_X0
sys.argv = ['pcb_layout3.py'] + sys.argv[1:]
sys.exit(L.main())
