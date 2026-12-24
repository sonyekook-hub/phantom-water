# Draft report for the EPANET developers (not sent)

**Title:** Water quality: a pipe can hold more water than its volume after a cycle in `sortnodes()`; ages too high, mass balance ratio still 1.000

**Versions:** 2.2 (4d8d82d), 2.3.5 (444725f), dev (610d4eb, 24 December 2026). EPANET 2.1 is also off in this case, but there it is the known limit of long time steps that the 2.2 engine removed (#160, #297, Davis et al. 2018). EPANET-MSX 2.0.0 has the same two functions in `msxqual.c`, and its library in WNTR gives the same ages at the first four steps of the table below (`study/msx.py`).

**Smallest case.** `networks/ring.inp`: reservoir, 100 m pipe, a pump with a 10 m return pipe, 100 m pipe, one demand of 2 L/s, all 100 mm. The flow is steady, so the age at the demand must be volume / flow = 0.2291 h.

| Quality step | Age at the demand | Mass balance ratio |
| --- | --- | --- |
| 1:00 | 15.183 h | 1.0005 |
| 0:15 | 3.959 h | 1.0005 |
| 0:05 | 1.465 h | 1.0003 |
| 0:01 | 0.468 h | 1.0000 |
| 2 s | 0.229 h | 1.0000 |

The return pipe is crossed in 2.6 s. Below that step the answer is right.

**Cause.** With a cycle, `selectnonstacknode()` places a node before one of its upstream neighbours. In `transport()` its inflow pipe is then drawn down first (`evalnodeinflow()` stops when the segments run out) and refilled second (`evalnodeoutflow()` adds the full `v`). If the travel time of the pipe is shorter than the quality step, the pipe ends the step with `v` instead of its own volume. The manual says that the total volume of the segments in a pipe does not change; here it does. In later steps the same volume goes in and out, so the surplus never leaves, also after the cycle has disappeared. `reactpipes()` ages the surplus as well, so the ratio stays near 1.

**When it happens.**

* Pumps with a return path. Issue #898 has a booster station that moves 21 L/s round a ring while the area uses 12. With the 5-minute step in that file the age at the taps, weighted by use, is 0.522 h. The exact value is 0.457 h.
* Small cycles from the hydraulic solution. EXNET (demand 3,246 L/s, `Accuracy 0.1` and quality step 1:00 in the file) has cycles of at most 2.2 L/s during the first two hours. The average age at the demand nodes is then 9.34 h for the rest of a ten-day run. With one-minute steps it is 5.41 h. With `Accuracy 0.001` the cycles are gone and 2.2 itself gives 5.41 h. In KL the cycles stay down to 0.00001, the strictest value an input file can set. At 0.000001 (through the toolkit) they are gone, and 2.2 gives 12.86 h instead of 14.03 h, as does the patched engine.
* In a public collection, 28 of 100 files have a cycle at some hour, and 11 hold at least 0.1% too much water with 1-hour steps (`study/scan.csv`). With the usual 5-minute steps the average age at the taps is at most 2.1% too high, but single nodes are further off: 98 of 871 in Kentucky 10 by more than 10% (J-68: 24.1 h instead of 13.6).

**Proposed change.** Three parts, 431 added lines with comments.

1. When a link runs dry, take the missing volume at the quality of its upstream node and store the volume in `PassedVol`, so that `evalnodeoutflow()` leaves it out. Links with `ZERO_FLOW` are skipped. This is the repair itself, about 15 lines.
2. The quality needed there is the one the upstream node gets in the same step. `sortnodes()` sets a flag when it has to break a cycle. If the flag is set, `solveloops()` runs before the node loop. For every node it adds up the volume and mass that come from the segments already in the inflow links, and for every link the volume that crosses it within the step. Then it sweeps over the nodes between the two ends of the cycle in sorted order until their quality changes by less than 1e-6 of the quality tolerance. It only reads the segments. If 50 sweeps are not enough, because a loop mostly feeds itself, `solvecuts()` finds the quality at the nodes where the sorted order cuts a loop: one sweep per cut gives a small matrix, and an elimination without pivoting solves it.
3. `adjustmix()` puts tanks (all four mixing models) and quality sources into the same balance.

| Quality step | Age at the demand | Mass balance ratio |
| --- | --- | --- |
| 1:00, 0:15, 0:05 and 0:01 | 0.2291 h | 1.0000 |

**Checks.** `tests/run_tests.sh` runs them.

* Results for networks without cycles do not change in any digit (Net1, Net2, Net3, Richmond, D-Town, ky7 at two steps).
* 294 random networks with pumps that push water round, steady flow, 1-hour steps: the exact ages follow from linear equations. 2.2 is more than 1% off at some node in 254 of them, the repaired engine nowhere (largest error 0.07%).
* A balance kept from outside through the toolkit (`tests/ledger.c`: pipe volumes, flows, reported ages) is off by 112.9% for EXNET at 1-hour steps. With the change it closes to 0.00%.
* In EXNET all 1,893 nodes have the same age at 1-hour and 5-minute steps, to four decimals.
* Run time: no change for EXNET and KL. On Kentucky 5, with a cycle in every hour, the quality run takes 1.3 times as long with 5-minute steps and 2.4 times with 1-hour steps.

**Not covered.** A quality source at a tank that lies on a cycle: the quality of the step before is used, without the source.

**A smaller variant.** Part 1 alone, with the quality the upstream node had one step earlier, needs about 30 lines. It also removes the surplus and converges as the step gets shorter. In the small case at 1-hour steps it needs about 60 steps to settle, and the mass balance ratio reads 0.967 after ten days.

This report and the patch were prepared with help from an AI assistant and checked by the runs in `tests/`.
