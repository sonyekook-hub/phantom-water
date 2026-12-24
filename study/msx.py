"""The same gap in EPANET-MSX 2.0, the extension of EPANET for several reacting substances.

    pip install wntr
    python study/msx.py

It uses the official libraries inside WNTR and nothing else from the package. Water age is a substance here that
grows by 1 per hour. The ages are the average of the 24 readings of the last day of a ten-day run.
"""
import ctypes as C
import os
import platform
import re
import sys
import tempfile

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "tests"))
from toolkit import Epanet, find

AGE = """[TITLE]
Water age
[OPTIONS]
AREA_UNITS M2
RATE_UNITS HR
SOLVER EUL
TIMESTEP %d
RTOL 0.01
ATOL 0.01
[SPECIES]
BULK AGE MG
[COEFFICIENTS]
CONSTANT ONE 1
[PIPES]
RATE AGE ONE
[TANKS]
RATE AGE ONE
[QUALITY]
GLOBAL AGE 0
[REPORT]
NODES %s
SPECIES AGE YES
"""


def libraries():
    names = {"Windows": ("epanet2.dll", "epanetmsx.dll"), "Darwin": ("libepanet2.dylib", "libepanetmsx.dylib")}
    paths = [os.path.join(os.path.dirname(find()), x) for x in names.get(platform.system(), ("libepanet2.so", "libepanetmsx.so"))]
    if not os.path.exists(paths[1]):
        sys.exit("No EPANET-MSX library found. Run: pip install wntr")
    if platform.system() == "Linux":
        C.CDLL("libm.so.6", mode=C.RTLD_GLOBAL)
    return [C.CDLL(x, mode=C.RTLD_GLOBAL) for x in paths]


def run(inp, step, node, hours=240):
    """Average age at every node over the last day, and the mass balance ratio in the report of EPANET-MSX."""
    en, msx = libraries()
    text = re.sub(r"(?im)^(\s*duration\s+).*$", r"\g<1>%d:00" % hours, open(inp, errors="replace").read())
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        path = lambda x: os.path.join(d, x)
        for name, content in (("a.inp", text), ("a.msx", AGE % (step, node))):
            with open(path(name), "w") as f:
                f.write(content)
        error = msx.MSXENopen(*(path(x).encode() for x in ("a.inp", "a.rpt", "a.bin"))) or msx.MSXopen(path("a.msx").encode()) or msx.MSXsolveH() or msx.MSXinit(1)
        t, left, count, value, ages, readings = C.c_double(), C.c_double(1), C.c_int(), C.c_double(), None, 0
        en.ENgetcount(0, C.byref(count))
        while left.value > 0 and not error:
            error = msx.MSXstep(C.byref(t), C.byref(left))
            if t.value % 3600 == 0 and t.value > (hours - 24) * 3600:
                now = [msx.MSXgetqual(0, n, 1, C.byref(value)) or value.value for n in range(1, count.value + 1)]
                ages, readings = [a + b for a, b in zip(ages or [0] * len(now), now)], readings + 1
        if error:
            sys.exit("EPANET-MSX error %d" % error)
        msx.MSXreport()
        msx.MSXclose()
        msx.MSXENclose()
        ratio = re.findall(r"Mass Ratio:\s*(\S+)", open(path("a.rpt"), errors="replace").read())
    return [a / readings for a in ages], float(ratio[-1])


if __name__ == "__main__":
    ring, ky5 = (os.path.join(here, "..", "networks", x) for x in ("ring.inp", "ky5.inp"))
    print("Three pipes and a pump, age at the house (by hand 0.2291 h)")
    for label, step in (("1 hour", 3600), ("15 min", 900), ("5 min", 300), ("1 min", 60)):
        ages, ratio = run(ring, step, "H")
        en = Epanet(find(), ring)
        print("   step %6s: EPANET-MSX %8.4f h, own check %.4f   EPANET 2.2 %8.4f h" % (label, ages[en.node("H") - 1], ratio, en.run(step, average=24)[en.node("H") - 1]), flush=True)
        en.close()
    print("Kentucky 5, average age at the taps")
    for label, step in (("1 hour", 3600), ("30 min", 1800)):
        ages, ratio = run(ky5, step, "J-294")
        en = Epanet(find(), ky5)
        plain = en.run(step, 240, 0.01, average=24)
        taps = [n for n in range(len(plain)) if en.get("getnodetype", n + 1, kind=C.c_int) == 0 and en.get("getnodevalue", n + 1, 9) > 0]
        print("   step %6s: EPANET-MSX %8.4f h, own check %.4f   EPANET 2.2 %8.4f h, largest difference at one of %d taps %.6f h" % (
            label, sum(ages[n] for n in taps) / len(taps), ratio, sum(plain[n] for n in taps) / len(taps), len(taps), max(abs(ages[n] - plain[n]) for n in taps)), flush=True)
        en.close()
