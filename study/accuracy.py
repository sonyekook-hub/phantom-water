"""Does a stricter accuracy setting for the flows remove the loop?   pip install wntr;  python study/accuracy.py

Official EPANET 2.2, one-hour steps, ten days. Average water age at the taps over the last day.
EXNET and KL have no pump, so a loop in their flows can only be an error in the solution. EPANET does not let an
input file ask for less than 0.00001. The last line of each network goes further, through the toolkit.
"""
import ctypes as C
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tests"))
from toolkit import Epanet, find

networks = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "networks")
for name in ("EXNET", "KL_half_empty"):
    for accuracy in (None, 0.001, 0.00001, 0.000001):
        en = Epanet(find(), os.path.join(networks, name + ".inp"))
        if accuracy:
            en("setoption", 1, en.real(accuracy))                 # 1 = accuracy
        else:
            accuracy = "%g, as in the file" % en.get("getoption", 1)
        ages = en.run(3600, 240, 0.01, average=24)
        taps = [i for i in range(1, len(ages) + 1) if en.get("getnodetype", i, kind=C.c_int) == 0 and en.get("getnodevalue", i, 9) > 0]
        print("%-14s accuracy %-22s average age %6.2f h" % (name, accuracy if isinstance(accuracy, str) else "%.6f" % accuracy, sum(ages[i - 1] for i in taps) / len(taps)))
        en.close()
