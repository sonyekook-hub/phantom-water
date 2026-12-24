"""Runs every .inp file of a folder for ten days and writes scan.csv, one line per different file.

    patch -d <epanet> -p1 --binary < src/instrumented-2.2.patch
    gcc -O3 -w -I<epanet>/include -I<epanet>/src -o scan study/scan.c <epanet>/src/*.c -lm
    python study/scan.py ./scan /path/to/EPANET-Benchmarks [processor seconds allowed per run, default 1500]

<epanet> is a copy of EPANET 2.2. Files that differ only in spaces, comments or capitals count as one.
Results are kept in scan.json, so a stopped run goes on where it was. It needs Linux or a Mac.
"""
import csv, hashlib, json, os, re, resource, subprocess, sys, tempfile

exe, folder = os.path.abspath(sys.argv[1]), sys.argv[2]
limit = int(sys.argv[3]) if len(sys.argv) > 3 else 1500


def key(path):
    text = re.sub(rb";[^\n]*", b"", open(path, "rb").read())
    return hashlib.md5(re.sub(rb"\s+", b" ", text).lower()).hexdigest()


def run(path, step, repair, tolerance=0.01):
    """One run in its own folder: the numbers scan.c prints, and the average at every tap."""
    with tempfile.TemporaryDirectory() as d:
        p = subprocess.run([exe, os.path.abspath(path), str(step), str(repair), "240", str(tolerance), "age", "taps"], cwd=d, capture_output=True,
                           text=True, preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_CPU, (limit, limit + 9)))
        try:
            r = json.loads(p.stdout.strip().split("\n")[-1])
        except ValueError:
            return {"error": "time" if p.returncode < 0 and p.returncode != -11 else "stopped"}, {}
        taps = {}
        if os.path.exists(os.path.join(d, "taps")):
            for line in open(os.path.join(d, "taps")):
                name, age = line.rsplit(None, 1)
                taps[name] = float(age)
        return r, taps


def job(path):
    hour, _ = run(path, 3600, 0)
    r = {"hour": hour}
    if "error" in hour:
        return r
    r["own"], taps = run(path, 0, 0)
    if max(x.get("extra_peak_percent", 0) for x in r.values()) > 1e-3:
        r["hour_repaired"], _ = run(path, 3600, 1)
        r["minute"], _ = run(path, 60, 0, 0.1)          # EPANET 2.2 with one-minute steps, to compare with
        if taps:
            r["own_repaired"], fixed = run(path, 0, 1)
            if fixed:
                worst = max(taps, key=lambda n: taps[n] - fixed[n])
                old = sum(taps[n] > 1.1 * fixed[n] and taps[n] - fixed[n] > 0.1 for n in taps)
                young = sum(taps[n] < 0.9 * fixed[n] and fixed[n] - taps[n] > 0.1 for n in taps)
                r["taps"] = [len(taps), old, young, worst, taps[worst], fixed[worst]]
    return r


HEAD = ["file", "copies", "nodes", "pipes", "pumps", "tanks", "step_in_file_s", "step_used_for_1h_s", "hours_run", "hours_with_loop",
        "extra_water_percent_1h", "age_1h_h", "age_1h_repaired_h", "age_1min_h", "own_check_1h", "own_check_1h_repaired",
        "extra_water_percent_file_step", "age_file_step_h", "age_file_step_repaired_h", "taps", "taps_10_percent_too_old", "taps_10_percent_too_young",
        "worst_tap", "worst_tap_h", "worst_tap_repaired_h", "note"]


def line(r):
    """The numbers of one file. An age of -1 means that no tap used water on the last day."""
    get = lambda part, name: "" if r.get(part, {}).get(name, -1) == -1 else r[part][name]
    hour = r["hour"]
    return [hour["nodes"], hour["pipes"], hour["pumps"], hour["tanks"], hour["step_in_file"], hour["step"], hour["hours_reached"], hour["hours_with_loop"],
            hour["extra_peak_percent"], get("hour", "mean_at_taps"), get("hour_repaired", "mean_at_taps"), get("minute", "mean_at_taps"), hour["own_check"],
            get("hour_repaired", "own_check"), get("own", "extra_peak_percent"), get("own", "mean_at_taps"), get("own_repaired", "mean_at_taps")] + r.get("taps", [""] * 6)


if __name__ == "__main__":
    files = {}
    for root, dirs, names in os.walk(folder):
        dirs[:] = sorted(x for x in dirs if x != ".git")
        for n in sorted(names):
            if n.lower().endswith(".inp"):
                files.setdefault(key(os.path.join(root, n)), []).append(os.path.relpath(os.path.join(root, n), folder))
    done = json.load(open("scan.json")) if os.path.exists("scan.json") else {}
    for k, names in sorted(files.items(), key=lambda x: os.path.getsize(os.path.join(folder, x[1][0]))):
        if k not in done:
            done[k] = job(os.path.join(folder, names[0]))
            with open("scan.json", "w") as f:
                json.dump(done, f, indent=1)
            print(names[0], done[k]["hour"].get("error", done[k]["hour"].get("extra_peak_percent")), flush=True)

    seen = {}
    with open("scan.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(HEAD)
        for k, names in sorted(files.items(), key=lambda x: x[1][0].lower()):
            r = done[k]
            hour = r["hour"]
            if "error" in hour:
                note = {"time": "over the time limit", "stopped": "EPANET 2.2 stops without a message"}.get(hour["error"], "EPANET 2.2 reports error %s" % hour["error"])
                w.writerow([names[0], len(names) - 1] + [""] * (len(HEAD) - 3) + [note])
                continue
            numbers = line(r)
            same = seen.setdefault(json.dumps(numbers[:4] + numbers[6:]), names[0])
            note = []
            if same != names[0]:
                note.append("same numbers as " + same)
            if hour["hours_reached"] < 240:
                note.append("the flows cannot be solved after hour %.0f" % hour["hours_reached"])
            elif hour["mean_at_taps"] < 0:
                note.append("no water use on the last day")
            if "error" in r["own"]:
                note.append("the step in the file takes too long")
            w.writerow([names[0], len(names) - 1] + numbers + ["; ".join(note)])
