"""Calls an official EPANET library directly. No code of this repository runs inside it.

The library is taken from the package WNTR (US EPA) or EPyT (KIOS), whichever is installed:
    pip install wntr
Only the library file inside the package is used. To test another one, give its path.
"""
import ctypes as C
import glob
import importlib.util
import os
import platform
import sys
import tempfile

DIAMETER, LENGTH, FLOW, QUALITY = 0, 1, 8, 12          # numbers of the values in the toolkit


def find(old=False):
    """Path of the EPANET 2.2 library, or of the one before it (2.1) with old=True."""
    arm = platform.machine() in ("arm64", "aarch64")
    wntr = {"Windows": "windows-x64", "Darwin": "darwin-arm" if arm else "darwin-x64"}.get(platform.system(), "linux-x64")
    epyt = {"Windows": "win", "Darwin": "mac"}.get(platform.system(), "glnx")
    names = ("*epanet20.*",) if old else ("*epanet22.*", "*epanet2.*")
    for package, inside in (("wntr", "epanet/libepanet/" + wntr), ("epyt", "libraries/" + epyt)):
        spec = importlib.util.find_spec(package)
        for folder in (spec.submodule_search_locations or []) if spec else []:
            for name in names:
                for path in sorted(glob.glob(os.path.join(folder, inside, name))):
                    if path.endswith((".dll", ".so", ".dylib")):
                        return path
    sys.exit("No EPANET 2.1 library found." if old else "No EPANET library found. Run: pip install wntr")


class Epanet:
    def __init__(self, path, inp):
        if platform.system() == "Linux":
            C.CDLL("libm.so.6", mode=C.RTLD_GLOBAL)
        self.lib, self.tmp = C.CDLL(os.path.abspath(path)), tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.new = hasattr(self.lib, "EN_createproject")          # EPANET 2.2 and later
        self.real = C.c_double if self.new else C.c_float
        self.ph = C.c_void_p()
        if self.new:
            self.lib.EN_createproject(C.byref(self.ph))
        files = [os.path.join(self.tmp.name, x).encode() for x in ("a.rpt", "a.bin")]
        code = self("open", os.fspath(inp).encode(), *files)
        if code > 100:
            sys.exit("EPANET error %d in %s" % (code, inp))

    def __call__(self, name, *a):
        return getattr(self.lib, "EN_" + name)(self.ph, *a) if self.new else getattr(self.lib, "EN" + name)(*a)

    def get(self, name, *a, kind=None):
        x = (kind or self.real)()
        self(name, *a, C.byref(x))
        return x.value

    def version(self):
        v = C.c_int()
        (self.lib.EN_getversion if self.new else self.lib.ENgetversion)(C.byref(v))
        return "%d.%d" % (v.value // 10000, v.value // 100 % 100) + (".%d" % (v.value % 100) if v.value % 100 else "")

    def run(self, step, hours=None, tolerance=None, average=0):
        """Water age with this quality step in seconds. Returns the age at every node at the end, in hours,
        or the average of the readings of the last hours of the run."""
        if hours:
            self("settimeparam", 0, C.c_long(hours * 3600))
        self("setqualtype", 2, b"", b"", b"")                   # 2 = water age
        self("settimeparam", 2, C.c_long(step))
        if tolerance:
            self("setoption", 2, self.real(tolerance))
        self("solveH"), self("openQ"), self("initQ", 0)
        t, left, count = C.c_long(), C.c_long(), self.get("getcount", 0, kind=C.c_int)
        end, readings = self.get("gettimeparam", 0, kind=C.c_long), []
        while True:
            self("runQ", C.byref(t))
            if t.value == end or (t.value % 3600 == 0 and t.value > end - average * 3600):
                readings.append([self.get("getnodevalue", n, QUALITY) for n in range(1, count + 1)])
            self("nextQ", C.byref(left))
            if left.value <= 0:
                break
        self.check = self.get("getstatistic", 4) if self.new else None    # EPANET's own mass balance ratio
        self.flows = [self.get("getlinkvalue", k, FLOW) for k in range(1, self.get("getcount", 2, kind=C.c_int) + 1)]
        self("closeQ")
        return [sum(x) / len(readings) for x in zip(*readings)]

    def close(self):
        self("close")
        if self.new:
            self.lib.EN_deleteproject(self.ph)

    def node(self, name):
        i = C.c_int()
        self("getnodeindex", name.encode(), C.byref(i))
        return i.value
