"""Three pipes, one pump, one house: does EPANET get the age of the water right?

    pip install wntr
    python tests/check_ring.py [another EPANET library]

The right answer needs no simulator. In a steady flow with one way out, the average age there is
volume / flow = 1.649 m3 / 2 L/s = 0.2291 h, whatever happens in between.
"""
import math
import os
import sys

from toolkit import Epanet, find

ring = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "networks", "ring.inp")
truth = math.pi / 4 * 0.1 ** 2 * (100 + 10 + 100) / 0.002 / 3600
print("by hand:                  %8.4f h" % truth)
for label, step in (("1 hour", 3600), ("30 min", 1800), ("15 min", 900), ("5 min", 300), ("1 min", 60)):
    en = Epanet(sys.argv[1] if len(sys.argv) > 1 else find(), ring)
    age = en.run(step)[en.node("H") - 1]
    print("EPANET %s, step %6s: %8.4f h   %5.1f times the right answer, own check %.4f" % (en.version(), label, age, age / truth, en.check))
    en.close()
