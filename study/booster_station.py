"""The booster station of issue 898 in EPANET's public issue list.   pip install wntr;  python study/booster_station.py file.inp

Its owner asked why 20 L/s run through the station when the area needs 1 to 11 L/s. The file is not copied here. Save the
text from [TITLE] to [END] in https://github.com/OpenWaterAnalytics/EPANET/issues/898 as file.inp and run this script.
The flows are steady, so linear equations give the exact ages (see tests/random_loops.py).
"""
import ctypes as C
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tests"))
from random_loops import exact
from toolkit import Epanet, find

for step in (3600, 300, 60):
    en = Epanet(sys.argv[2] if len(sys.argv) > 2 else find(), sys.argv[1])
    ages = en.run(step, 240, 0.001)
    right, _ = exact(en)
    use = [en.get("getnodevalue", i, 9) if en.get("getnodetype", i, kind=C.c_int) == 0 else 0 for i in range(1, len(ages) + 1)]
    mean = lambda a: sum(x * max(0, q) for x, q in zip(a, use) if q > 0) / sum(max(0, q) for q in use)
    print("%4d s steps: water at the taps %.3f h, exact %.3f h (weighted by use), %+.1f%%" % (step, mean(ages), mean(right), 100 * (mean(ages) / mean(right) - 1)))
    en.close()
