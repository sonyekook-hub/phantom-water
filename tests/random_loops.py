"""Small random networks with pumps that push water round in circles, and an exact answer for every one.

    python tests/random_loops.py [networks, default 100] [step in seconds, default 3600] [EPANET library]

The flows are steady, so the age at every point follows from one linear equation per point:
    age = sum(inflow x (age upstream + volume / flow of the pipe)) / sum(inflow)
Solving them needs no time step. EPANET runs until its ages stop changing (2,000 hours) and is compared with them.
"""
import math
import os
import random
import sys
import tempfile

import numpy as np

from toolkit import DIAMETER, FLOW, LENGTH, Epanet, find
import ctypes as C


def network(seed):
    r = random.Random(seed)
    n = r.randint(4, 14)
    points = ["J%d" % i for i in range(1, n + 1)]
    use = {p: round(r.uniform(0.2, 4), 2) if r.random() < 0.5 else 0 for p in points}
    if not any(use.values()):
        use[points[-1]] = 1.0
    ends = [("R", points[0])] + [(points[r.randrange(i)], points[i]) for i in range(1, n)]
    ends += [tuple(r.sample(points, 2)) for _ in range(r.randint(0, 4))]
    pipes = ["P%d %s %s %.1f %d 130 0 Open" % (i, a, b, 10 ** r.uniform(0.5, 2.7), r.choice([80, 100, 150, 200, 300])) for i, (a, b) in enumerate(ends)]
    pumps = ["U%d %s %s HEAD C%d" % ((i,) + tuple(r.sample(points, 2)) + (i,)) for i in range(r.randint(1, 3))]
    curves = ["C%d %.1f %.1f" % (i, 10 ** r.uniform(0.3, 2), r.uniform(2, 30)) for i in range(3)]
    return "\n".join(["[JUNCTIONS]"] + ["%s 0 %s" % (p, use[p]) for p in points] + ["[RESERVOIRS]", "R 60", "[PIPES]"] + pipes + ["[PUMPS]"] + pumps + ["[CURVES]"] + curves + [
        "[TIMES]", "Duration 2000:00", "Hydraulic Timestep 1:00", "Quality Timestep 1:00", "Report Timestep 1:00", "Pattern Timestep 1:00",
        "[OPTIONS]", "Units LPS", "Headloss H-W", "Quality Age", "Accuracy 0.00000001", "Trials 500", "Tolerance 0.0001", "[REPORT]", "Status No", "Summary No", "[END]", ""])


def exact(en):
    """Ages from the linear equations, and True if some water runs in a circle."""
    n, links = en.get("getcount", 0, kind=C.c_int), []
    for k, q in enumerate(en.flows, 1):
        a, b, kind = C.c_int(), C.c_int(), en.get("getlinktype", k, kind=C.c_int)
        en("getlinknodes", k, C.byref(a), C.byref(b))
        if abs(q) < 3.2e-4:                      # EPANET treats less than 0.005 gallons a minute as no flow
            continue
        volume = math.pi / 4 * (en.get("getlinkvalue", k, DIAMETER) / 1000) ** 2 * en.get("getlinkvalue", k, LENGTH) if kind <= 1 else 0
        links.append((a.value - 1, b.value - 1, q / 1000, volume) if q > 0 else (b.value - 1, a.value - 1, -q / 1000, volume))
    # water that never came from the reservoir turns in a closed circle and only gets older
    fresh = {i for i in range(n) if en.get("getnodetype", i + 1, kind=C.c_int) == 1}
    while True:
        more = {b for a, b, _, _ in links if a in fresh} - fresh
        if not more:
            break
        fresh |= more
    inflow = np.zeros(n)
    for _, b, q, _ in links:
        inflow[b] += q
    m, rhs = np.eye(n), np.zeros(n)
    for a, b, q, volume in links:
        if b in fresh and en.get("getnodetype", b + 1, kind=C.c_int) == 0:
            m[b, a] -= q / inflow[b]
            rhs[b] += volume / inflow[b] / 3600
    ages = np.linalg.solve(m, rhs)
    ages[[i for i in range(n) if i not in fresh]] = np.nan
    # peel off points without inflow; what is left at the end runs in circles
    left, ways = set(range(n)), [(a, b) for a, b, _, _ in links]
    while True:
        first = {i for i in left if not any(b == i and a in left for a, b in ways)}
        if not first:
            break
        left -= first
    return ages, any(b in left and a in left for a, b in ways)


if __name__ == "__main__":
    count, step = int(sys.argv[1]) if len(sys.argv) > 1 else 100, int(sys.argv[2]) if len(sys.argv) > 2 else 3600
    path, worst, version = sys.argv[3] if len(sys.argv) > 3 else find(), [], ""
    with tempfile.TemporaryDirectory() as d:
        for seed in range(count):
            inp = os.path.join(d, "a.inp")
            with open(inp, "w") as f:
                f.write(network(seed))
            en = Epanet(path, inp)
            ages = np.array(en.run(step))
            right, circle = exact(en)
            version = en.version()
            en.close()
            fair = ~np.isnan(right) & (right > 1e-3) & (right < 60)      # leaves out corners where water hardly moves
            if circle and fair.any():
                worst.append((np.abs(ages - right)[fair] / right[fair]).max() * 100)
    worst = np.sort(worst)
    print("EPANET %s, %d s steps, %d random networks with water that runs in a circle" % (version, step, len(worst)))
    print("largest error at any point of a network: median %.3g%%, worst %.3g%%; more than 1%% off: %d networks" % (np.median(worst), worst[-1], (worst > 1).sum()))
    # EPANET lets very old water trickle out of pipes that stand still (issue 913). In a few networks that alone is 0.1%.
    sys.exit(0 if len(sys.argv) < 4 or worst[-1] < 0.5 else 1)
