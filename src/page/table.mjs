// Runs both engines on four networks with five time steps and writes table.json for figures.py. Usage: node table.mjs
import fs from 'fs'; import {engine} from '../engine.js';
process.chdir(new URL('.',import.meta.url).pathname);
const E=await engine(fs.readFileSync('../engine.wasm')), out={};
for(const f of ['ring','KL_half_empty','ky5','EXNET']){
  E.load(fs.readFileSync(`../../networks/${f}.inp`)); E.hydraulics(240); out[f]={};
  for(const q of [3600,1800,900,300,60]){
    const t0=performance.now(), a=E.run(q,0), t1=performance.now(), b=E.run(q,2), t2=performance.now();
    out[f][q]={epanet:+a.age.toFixed(5),repaired:+b.age.toFixed(5),check:+a.check.toFixed(5),check_repaired:+b.check.toFixed(5),extra_m3:+a.ghost.toFixed(3),volume_m3:+a.volume.toFixed(3),ms_epanet:Math.round(t1-t0),ms_repaired:Math.round(t2-t1)};
    console.log(f,q,JSON.stringify(out[f][q])) } }
fs.writeFileSync('table.json',JSON.stringify(out,null,1));
