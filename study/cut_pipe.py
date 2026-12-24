"""A single pipe cut into pieces: short pipes alone are not the problem any more.

    pip install wntr
    python study/cut_pipe.py

1 km of 200 mm pipe at 10 L/s holds the water for 0.873 h, however it is cut. EPANET 2.1 gets this wrong when a
piece holds less than one time step of flow. EPANET 2.2 visits the points from upstream to downstream and gets it right.
"""
import math
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tests"))
from toolkit import Epanet, find


def pipe(pieces):
    points = ["J%d 0 %d" % (i, 10 if i == pieces else 0) for i in range(1, pieces + 1)]
    pipes = ["P%d %s J%d %g 200 130 0 Open" % (i, "R" if i == 1 else "J%d" % (i - 1), i, 1000 / pieces) for i in range(1, pieces + 1)]
    return "\n".join(["[JUNCTIONS]"] + points + ["[RESERVOIRS]", "R 50", "[PIPES]"] + pipes + ["[TIMES]", "Duration 48:00", "Hydraulic Timestep 1:00",
        "Pattern Timestep 1:00", "Report Timestep 1:00", "[OPTIONS]", "Units LPS", "Headloss H-W", "Quality Age", "Tolerance 0.001", "[REPORT]", "Status No", "Summary No", "[END]", ""])


print("by hand: %.3f h" % (math.pi / 4 * 0.2 ** 2 * 1000 / 0.010 / 3600))
with tempfile.TemporaryDirectory() as d:
    inp = os.path.join(d, "a.inp")
    for library in (find(old=True), find()):
        for pieces in (1, 5, 50):
            with open(inp, "w") as f:
                f.write(pipe(pieces))
            row = []
            for label, step in (("1 hour", 3600), ("15 min", 900), ("5 min", 300), ("1 min", 60)):
                en = Epanet(library, inp)
                row.append("%s %.3f h" % (label, en.run(step)[en.node("J%d" % pieces) - 1]))
                version = en.version()
                en.close()
            print("EPANET %s, %2d pieces: %s" % (version, pieces, ", ".join(row)))
