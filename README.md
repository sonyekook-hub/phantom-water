# Phantom Water

**Try it:** https://sonyekook-hub.github.io/phantom-water/ · **Video:** https://sonyekook-hub.github.io/phantom-water/demo.mp4

![By hand the water at the house is 14 minutes old. EPANET 2.2 says 15 hours 11 minutes with one-hour steps and 88 minutes with five-minute steps.](docs/cover.png)

EPANET is the free simulator water engineers use to work out how old the water at a tap is. When water runs in a loop, EPANET can keep water in pipes that are already full. The extra water makes the reported ages too high, and EPANET's own mass balance does not show it.

Open `index.html` to see it, change the time step, compare the original engine with a repaired one, or try your own `.inp` file. Nothing is uploaded.

## Check it in one minute

Three pipes, one pump, one house. The pipes hold 1.649 m³ and the house uses 2 litres a second, so the water is 0.2291 hours old.

With the EPANET program: open `networks/ring.inp`, run it and look at the water age at point H on day ten. It says 1.47 hours.

With Python: this uses the EPANET 2.2 library that the US EPA ships with WNTR, and nothing else from the package. No code of this repository runs inside it.

```
pip install wntr
python tests/check_ring.py
```

```
by hand:                    0.2291 h
EPANET 2.2, step 1 hour:  15.1829 h    66.3 times the right answer, own check 1.0005
EPANET 2.2, step 30 min:   7.7005 h    33.6 times the right answer, own check 1.0005
EPANET 2.2, step 15 min:   3.9594 h    17.3 times the right answer, own check 1.0005
EPANET 2.2, step  5 min:   1.4652 h     6.4 times the right answer, own check 1.0003
EPANET 2.2, step  1 min:   0.4676 h     2.0 times the right answer, own check 1.0000
```

## Why it happens

In each time step EPANET visits the nodes from upstream to downstream. It pours one step of flow into a pipe, then takes the same amount out at the far end (`transport()` in `src/qualroute.c`).

When water runs in a circle no such order exists. `selectnonstacknode()` picks a node and starts there. Some nodes are now visited before the nodes that feed them. The pipe between them is emptied first and filled second, and it ends the step holding a whole step of flow. A pipe that holds 79 litres can end up with 107,746.

After that, equal amounts go in and out. The extra water stays, even when the loop is gone. EPANET adds age to that water too, so its mass balance closes.

A loop can be real, such as a pump with a return pipe. It can also be a small error in the flows. EXNET uses 3,246 litres a second. Its file accepts a rough flow solution (`Accuracy 0.1`), which leaves a loop of at most 2.2 litres a second that is gone after two hours. Ten days later the pipes still hold 46,829 m³ too much, more than their own volume.

## What was known before

* Davis, Janke and Taxon showed in 2018 that EPANET 2.0 can lose or create mass when water crosses a pipe within one time step. They also noted that recirculating flow needs special care ([paper](https://doi.org/10.5194/dwes-11-25-2018)).
* EPANET 2.2 got a new water quality engine for that reason, which visits the nodes in topological order (`ReleaseNotes2_2.md`). It solves the problem for water that runs from start to end. `study/cut_pipe.py` cuts one pipe into 50 pieces. After 48 hours with one-hour steps EPANET 2.1 says the water is 48 hours old, EPANET 2.2 the right 0.87.
* The code of 2.2 knows that cycles exist and picks a node when it meets one. I found nothing about what this does to the water in the pipes: not in chapter 12 of the [manual](https://epanet22.readthedocs.io/en/latest/12_analysis_algorithms.html), which says the total volume in a pipe does not change, not in the release notes, not in the issues and pull requests of EPANET (searched on 24 December 2026 for sortnodes, topological, cycle, loop, recirculation, water age, mass balance, quality time step, segment volume), and not in the [review of October 2026](https://github.com/epanet-js/epanet-code-review) that lists 109 bugs.

## The ledger

Every drop in the pipes gets one hour older per hour, and age leaves only with the water. So over any window

    volume of the pipes and tanks x time = age carried out + growth of the stored age

`tests/ledger.c` keeps these books from outside, with pipe sizes, flows and reported ages from the public toolkit. With one-hour steps:

| Network | Gap, EPANET 2.2 | EPANET's own check | Gap, repaired | Own check, repaired |
| --- | --- | --- | --- | --- |
| Three pipes and a pump | 6,527.94% | 1.0005 | 0.00% | 1.0000 |
| KL, half empty | 10.87% | 1.0004 | 0.00% | 1.0000 |
| EXNET | 112.89% | 1.0022 | 0.00% | 1.0000 |

The first gap is so large because the network is so small: the return pipe takes in a full hour of flow, 65 times the water in all three pipes.

## The repair

If a pipe runs dry in the middle of a step, the missing water must have crossed the whole pipe within that step. The repair takes it from the upstream node and remembers the volume, so that it is not poured into the pipe a second time.

That water has the quality the upstream node gets in this very step. In a loop these qualities depend on each other. `solveloops()` finds them first: it goes round the loop until the numbers stop changing, and only reads what is in the pipes. A loop that mostly feeds itself settles too slowly for that. After 50 rounds `solvecuts()` solves it as a small set of linear equations, one for each node where the sorted order cuts a loop. Then the normal step runs with the right numbers.

For the small loop the age is now 0.2291 h and EPANET's own mass balance 1.0000 at every time step. The patch adds 431 lines, 114 of them comments or blank. Without a loop the answers stay the same to the last digit.

| Patch | For |
| --- | --- |
| `patch/phantom-water-2.2.patch` | EPANET 2.2, the US EPA release |
| `patch/phantom-water-2.3.5.patch` | EPANET 2.3.5 |
| `patch/phantom-water-dev-2026-12-24.patch` | the development branch on 24 December 2026 (commit 610d4eb) |

To apply one: `patch -d <epanet> -p1 --binary < patch/phantom-water-2.2.patch`

The EPANET developers have not reviewed it yet. `docs/issue.md` is a draft report for them.

## Tests

```
tests/run_tests.sh /path/to/EPANET-2.2
tests/run_tests.sh /path/to/EPANET-2.3.5 patch/phantom-water-2.3.5.patch
```

1. The three-pipe loop gives 0.2291 h and a mass balance of 1.0000 at every time step. So does the same file with a chlorine booster in the loop. When the house draws 1,500 times less than the pump turns, the age is 22.907 h, as by hand.
2. Six networks without loops give the same numbers as before, to 17 digits.
3. Three networks with loops, one-hour steps against five-minute steps. In EXNET all 1,893 nodes must agree.
4. The ledger of three networks closes to 0.00%.
5. Small random networks with pumps that push water round. The flows are steady, so linear equations give the exact age at every node without a time step (`tests/random_loops.py`, needs Python and NumPy; left out if they are missing).

It needs gcc, patch and awk. It takes a few minutes.

`python tests/random_loops.py 300 3600 <library>` makes 300 random networks; in 294 of them water runs in a circle. With one-hour steps EPANET 2.2 is more than 1% off at some node in 254 of them, and in half of them some node shows more than 9 times the right age. Repaired, the largest error at any node of any network is 0.07%.

## Results

| Average water age, hours | Engine | 1 hour | 30 min | 15 min | 5 min | 1 min |
| --- | --- | --- | --- | --- | --- | --- |
| Three pipes and a pump (by hand 0.23) | EPANET 2.2 | 15.18 | 7.70 | 3.96 | 1.47 | 0.47 |
|  | Repaired | 0.23 | 0.23 | 0.23 | 0.23 | 0.23 |
| KL, half empty | EPANET 2.2 | 14.0 | 13.2 | 12.9 | 12.9 | 12.9 |
|  | Repaired | 12.9 | 12.9 | 12.9 | 12.9 | 12.9 |
| Kentucky 5 | EPANET 2.2 | 56.3 | 47.6 | 43.3 | 40.9 | 40.3 |
|  | Repaired | 40.3 | 40.2 | 40.2 | 40.2 | 40.2 |
| EXNET | EPANET 2.2 | 9.3 | 7.1 | 6.0 | 5.5 | 5.4 |
|  | Repaired | 5.4 | 5.4 | 5.4 | 5.4 | 5.4 |

Average age at the taps over the last day of a ten-day run. With even shorter steps the original engine gives 40.20 h for Kentucky 5 (30 seconds) and 40.18 h (10 seconds). In EXNET and KL the loop is only an error in the flows. With `Accuracy 0.001` instead of the 0.1 in the file EXNET never has a loop, and EPANET 2.2 itself gives 5.41 h with one-hour steps. KL needs 0.000001, and then EPANET 2.2 gives 12.86 h. Both are the numbers of the repaired engine (`study/accuracy.py`).

KL and Kentucky 5 have no answer by hand. There the short steps of the original engine are the comparison.

Averages here count every tap once. My companion project The Half-Empty Town counts every litre once, so the same network gives slightly different hours there. It also corrects the tank levels of the Kentucky files. Here all files run as published, so the tanks of Kentucky 5 hold more water and its ages are higher.

Shorter steps cost time. On EXNET the repaired engine gives the one-minute answer of EPANET 2.2 with one-hour steps, more than 200 times faster (`node study/speed.mjs`, processor time of the water quality part).

## How common it is

I ran files of a public collection for ten days, with one-hour steps and with the step written in the file. The scan covers the folders `asce-tf-wdst`, `collect-epanet-inp` and `L-Town`, files up to 3.4 MB: 123 different files. Of these, 9 cannot be opened by EPANET 2.2, 3 took too long and 11 gave the same numbers as another file. That leaves 100. Many are variants of the same town, for example 12 files of D-Town and 10 of Net1.

In 28 of the 100 water runs in a loop at some hour. With one-hour steps, eleven then hold at least 0.1% too much water, and in nine the average age at the taps comes out at least 1% too high. In the other two the age says nothing: the flows of BWSN 2 cannot be solved after hour 27, and in Kentucky 13 no water comes from the reservoir, so all water is as old as the run.

Most files ask for steps of five or six minutes. The average is then at most 2.1% too high. Single taps are further off. With the five-minute steps of their files, 98 of 871 taps in Kentucky 10 and 95 of 2,246 in Kentucky 12 come out more than 10% too old. J-68 in Kentucky 10 says 24.1 h instead of 13.6. With the 30-minute steps of its file, 221 of 392 taps in Kentucky 5 are more than 10% too old. A few taps come out too young, because the extra water also shifts when old water arrives (7 of 694 in Kentucky 11 and 59 in Kentucky 12 by more than 5%).

Repaired, all nine give the one-minute answer of the original engine within 0.3%, even with one-hour steps. (For the one-minute runs: `scan file.inp 60 0 240 .1`.)

| Network | Extra water, one-hour steps | Ages too high, one-hour steps | Ages too high, step in the file |
| --- | --- | --- | --- |
| EXNET | 113% | 72.7% | 72.7% (1 hour) |
| Kentucky 12 | 164% | 59.3% | 2.1% (5 min) |
| Wolf-Cordera, a variant | 26% | 50.4% | 1.5% (6 min) |
| Kentucky 5 | 104% | 39.7% | 18.5% (30 min) |
| Kentucky 10 | 33% | 27.1% | 1.5% (5 min) |
| Net1 with a breaker valve | 6% | 5.7% | 0.0% (5 min) |
| Kentucky 11 | 13% | 3.9% | 0.0% (5 min) |
| D-Town, a contest design | 4% | 2.1% (15 min is its longest) | 0.9% (5 min) |
| Kentucky 3 | 6% | 1.0% | 0.0% (5 min) |

`study/scan.csv` has every file. The table was made with an earlier version of the script that did not store single taps and one-minute runs; the numbers are the same. `study/scan.py` repeats the scan. `study/scan.c` runs one file; its last argument stores every tap. It also runs chlorine: `scan networks/ky5.inp 0 0 240 .0005 chlorine`. `study/loops.c` finds the loops of a network and the largest flow in them.

A user's file shows the same. In January 2026 the owner of a model asked in [issue 898](https://github.com/OpenWaterAnalytics/EPANET/issues/898) of EPANET why 20 L/s run round a booster station when the area needs 1 to 11. With the five-minute steps of that file the water at the taps, weighted by use, is 0.522 h old. The exact value is 0.457 h. With one-hour steps it is 1.287 h. `study/booster_station.py` repeats this.

## Other versions

I ran the official libraries that come with WNTR (EPANET 2.2) and EPyT (EPANET 2.3.5), and the development branch. The small loop, KL and EXNET give the same ages in all of them, wrong before and right after the repair. Kentucky 5 does not: the newer versions leave a pump off that 2.2 switches on, so the flows and the ages differ. With the 30-minute step of the file, 2.2 says 47.6 h (repaired 40.2) and 2.3.5 says 32.3 h (repaired 24.1).

EPANET 2.1 is also wrong in the small loop (17.0 h with one-hour steps). There it is the general limit of the old engine.

EPANET-MSX 2.0, the extension for several reacting substances, routes water in the same way (`evalnodeinflow()` and `evalnodeoutflow()` in its `msxqual.c`). Its official library in WNTR gives the same wrong ages: 15.18, 3.96, 1.47 and 0.47 h in the small loop, and the same average as EPANET 2.2 at each of the 392 taps of Kentucky 5. Its own mass balance reads 1.0005 or less in the small loop and 1.0039 or less in Kentucky 5 (`study/msx.py`). There is no patch for it here yet.

## What is where

| Path | What it is |
| --- | --- |
| `index.html` | The page, in one file |
| `patch/` | The repair for three versions |
| `tests/` | The checks above |
| `networks/` | The loop, KL with half of the blocks switched off, and eight published files |
| `src/web.c`, `src/engine.js` | The wrapper around EPANET and the layer that runs it in a browser |
| `src/instrumented-2.2.patch` | EPANET 2.2 with counters and both engines in one |
| `src/build_wasm.sh` | Builds `src/engine.wasm` |
| `src/page/` | The source of the page. `node src/page/build.mjs` writes `index.html` |
| `study/` | The scan of a public collection, the cut pipe, the accuracy setting, the booster station, EPANET-MSX and the run times |

## Limits

* Without a loop in the flow there is no extra water. Most models are fine.
* Without the repair, a shorter quality step makes the error smaller. If the loop is only an error in the flows, a stricter accuracy setting can remove it: in EXNET `Accuracy 0.001` is enough, in KL it takes 0.000001, and EPANET does not accept less than 0.00001 from an input file.
* One-hour steps blur what changes within the hour, with or without a loop. In Kentucky 5 single nodes differ by 2% on average from one-minute steps. In Kentucky 7, which has no loop, it is 1.6%.
* A chlorine source placed at a tank that lies on a loop is not covered. The quality of the step before is used, without the source. Boosters at junctions and all four tank models are covered.
* EPANET's own check can be off for other reasons. Files based on Net1 read 0.89, with or without the repair.
* The ages are model results. Nothing here was measured in a real network.

## Credits

EPANET 2.2 is by the US EPA and Open Water Analytics (MIT). The Kentucky networks are from Jolly, Lothes, Bryson and Ormsbee, [Research Database of Water Distribution System Models](https://doi.org/10.1061/(asce)wr.1943-5452.0000352), 2014. EXNET is from the University of Exeter. The files come from the [KIOS EPANET-Benchmarks](https://github.com/KIOS-Research/EPANET-Benchmarks) collection. The typeface is Spline Sans (OFL). I used Claude (Anthropic) to help write code, read the EPANET source, search for earlier reports and draft text.

MIT licence.
