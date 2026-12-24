// How much faster is one-hour routing with the repair than one-minute routing without it?   node study/speed.mjs
// Processor time of the water quality part of a ten-day run, in the engine of the page. The flows are computed before and are the same for both.
import { readFileSync } from 'node:fs';
import { engine } from '../src/engine.js';

const here = f => new URL(f, import.meta.url), E = await engine(readFileSync(here('../src/engine.wasm')));
const time = (step, mode) => { const t = process.cpuUsage(), r = E.run(step, mode), d = process.cpuUsage(t); return [(d.user + d.system) / 1000, r.age] };
for (const [name, file] of [['EXNET', 'EXNET'], ['Kentucky 5', 'ky5']]) {
  E.load(readFileSync(here(`../networks/${file}.inp`))); E.hydraulics(240); E.run(3600, 0); E.run(3600, 2);
  const [minute, age] = time(60, 0), hour = [0, 1, 2, 3].map(() => time(3600, 2)).sort((a, b) => a[0] - b[0])[0];
  console.log(`${name}: EPANET 2.2 with one-minute steps ${age.toFixed(2)} h in ${minute.toFixed(0)} ms, repaired with one-hour steps ${hour[1].toFixed(2)} h in ${hour[0].toFixed(0)} ms, ${(minute / hour[0]).toFixed(0)} times faster`);
}
