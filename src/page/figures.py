# Drawings, tables and text pieces for the page. Usage: python figures.py
# Numbers come from table.json (table.mjs) and ../../study/scan.csv (study/scan.py). The output is text.json, which build.mjs puts into the page.
import csv,json,os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
ink='#14171c'; g='#e8421f'
H='<defs><pattern id="%s" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="8" height="8" fill="#fff"/><rect width="3" height="8" fill="#e8421f"/></pattern><marker id="%sA" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L10 5L0 10z" fill="#14171c"/></marker></defs>'
ring=f'''<svg viewBox="0 0 520 236" role="img" aria-label="A reservoir feeds point A. A pump sends water from A to B and a short return pipe brings most of it back. Point B feeds a house." style="width:100%;height:auto;display:block;margin:8px 0 4px;font:500 18px 'Spline Sans',sans-serif">{H%("rh","rh")}
<style>#ret.ok{{stroke:{ink}}}#ret2.x{{display:none}}</style>
<path d="M66 122H176M344 122H446" stroke="{ink}" stroke-width="12"/>
<path d="M176 122C176 62 206 50 260 50S344 62 344 122" fill="none" stroke="{ink}" stroke-width="5"/>
<path id="ret" d="M344 122C344 176 314 188 260 188S176 176 176 122" fill="none" stroke="url(#rh)" stroke-width="22"/>
<path d="M14 84V146H66V84" fill="none" stroke="{ink}" stroke-width="3"/><rect x="14" y="98" width="52" height="48" fill="{ink}"/>
<circle cx="260" cy="50" r="21" fill="#fff" stroke="{ink}" stroke-width="3"/><path d="M252 39L272 50L252 61z" fill="{ink}"/>
<circle cx="176" cy="122" r="9" fill="#fff" stroke="{ink}" stroke-width="3"/><circle cx="344" cy="122" r="9" fill="#fff" stroke="{ink}" stroke-width="3"/>
<path d="M446 118L474 92L502 118V148H446z" fill="{ink}"/><rect x="467" y="128" width="14" height="20" fill="#fff"/>
<text x="121" y="104" text-anchor="middle">2 L/s</text><text x="396" y="104" text-anchor="middle">2 L/s</text><text x="260" y="96" text-anchor="middle">pump, 32 L/s</text><text x="260" y="224" text-anchor="middle">return pipe, 10 m, 30 L/s</text>
<path d="M288 162L262 162" stroke="{ink}" stroke-width="2.5" marker-end="url(#rhA)"/></svg>'''
def fr(body,i): return f'<svg viewBox="0 0 240 132" aria-hidden="true">{H%("f"+str(i),"f"+str(i))}{body}</svg>'
pipe=lambda f:f'<rect x="46" y="62" width="148" height="30" fill="{f}" stroke="{ink}" stroke-width="3"/>'
arr=lambda x,y,x2,i:f'<path d="M{x} {y}H{x2}" stroke="{ink}" stroke-width="4" marker-end="url(#f{i}A)"/>'
A1=fr(pipe(ink)+arr(6,77,34,1)+arr(202,77,228,1),1)
A2=fr(''.join(f'<path d="{d}" fill="none" stroke="{ink}" stroke-width="4" marker-end="url(#f2A)"/>' for d in ('M84 36C104 18 136 18 154 34','M170 52C178 72 176 88 164 100','M146 112C124 122 104 118 90 108','M74 92C64 74 66 60 74 48'))+''.join(f'<circle cx="{x}" cy="{y}" r="8" fill="#fff" stroke="{ink}" stroke-width="3"/>' for x,y in ((78,42),(162,42),(156,106),(82,102))),2)
A3=fr(f'<rect x="46" y="16" width="148" height="76" fill="url(#f3)" stroke="{g}" stroke-width="3"/><rect x="46" y="62" width="148" height="30" fill="{ink}"/>'+arr(6,40,34,3),3)
A4=fr(f'<rect x="46" y="16" width="148" height="46" fill="url(#f4)" stroke="{g}" stroke-width="3"/>'+pipe(ink)+arr(6,77,34,4)+arr(202,77,228,4)+f'<text x="120" y="122" text-anchor="middle" font-size="19" font-weight="500" font-family="Spline Sans,sans-serif" fill="{ink}">day 10</text>',4)
four=[('In, then out',"In every time step EPANET pours new water into a pipe, then lets the same amount out at the far end. The pipe stays exactly full.",A1),('A loop has no start',"To do this it works from upstream to downstream. When water runs in a circle there is no upstream. EPANET picks a point and begins.",A2),('Out, then in',"Now some pipes are emptied before they are filled. Then a whole step of flow is poured into a pipe that holds seconds of it.",A3),('It never leaves',"From then on equal amounts go in and out, so the extra water stays. In EXNET the loop is gone after two hours. The water is still there on day ten.",A4)]
code='''<span class="p">+  // A loop has no start, so first find the</span>
<span class="p">+  // new quality of its nodes: go round until</span>
<span class="p">+  // the numbers stop changing</span>
<span class="p">+  if (HasLoop) solveloops(dt);</span>
   ...
   // a pipe ran dry in the middle of the step
<span class="p">+  volin  += v;</span>
<span class="p">+  massin += v * NodeQual[upstream];</span>
<span class="p">+  PassedVol[k] = v;</span>
   ...
   // when the upstream node is processed
   v = |q| * dt;
<span class="p">+  v -= PassedVol[k];</span>'''
T={'RINGSVG':ring,'FOUR':''.join(f'<div>{s}<h3>{h}</h3><p>{p}</p></div>' for h,p,s in four),'CODE':code}

# The same answer at every time step
B=json.load(open('table.json')); STEP=('3600','1800','900','300','60'); rows=''
for name,key,d in (('Three pipes and a pump (by hand 0.23)','ring',2),('KL, half empty','KL_half_empty',1),('Kentucky 5','ky5',1),('EXNET','EXNET',1)):
    ref=B[key]['60']['repaired']
    for e,label in (('epanet','EPANET 2.2'),('repaired','Repaired')):
        rows+=f'<tr><td>{name if e=="epanet" else ""}</td><td>{label}</td>'+''.join(f'<td class="{"bad" if e=="epanet" and abs(B[key][q][e]/ref-1)>.02 else ""}">{B[key][q][e]:.{d}f}</td>' for q in STEP)+'</tr>'
T['REPAIR']='<table><thead><tr><th>Average water age, hours</th><th>Engine</th>'+''.join(f'<th>{x}</th>' for x in ('1 hour','30 min','15 min','5 min','1 min'))+'</tr></thead><tbody>'+rows+'</tbody></table>'

# How common it is
NAME={'exnet-3':'EXNET','ky12':'Kentucky 12','bocika-output':'Wolf-Cordera, a variant','ky5':'Kentucky 5','ky10':'Kentucky 10','NET1-PBV':'Net1 with a breaker valve','ky11':'Kentucky 11','8_Yoo':'D-Town, a contest design','ky3':'Kentucky 3'}
WORD='zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen'.split()
R=[r for r in csv.DictReader(open('../../study/scan.csv')) if not r['note']]; X=lambda r,k:float(r[k]) if r[k] else None
hit=[r for r in R if X(r,'extra_water_percent_1h')>=.1]; loops=sum(X(r,'hours_or_steps_with_a_new_loop')>0 for r in R)
off=lambda r,s:(X(r,f'age_{s}_h')/X(r,f'age_{s}_repaired_h')-1)*100 if r[f'age_{s}_repaired_h'] else None
top=sorted((r for r in hit if (off(r,'1h') or 0)>=1),key=lambda r:-off(r,'1h')); step=lambda r:int(r['step_in_file_s']); short=max(off(r,'file_step') for r in top if step(r)<=360)
say=lambda s:'1 hour' if s==3600 else f'{s//60} min'
T['SCANH']=f'{WORD[len(hit)].capitalize()} of {len(R)} public files'
T['SCANP']=f"""<p>I ran files from a public collection for ten days, with one-hour steps and with the step written in the file. {len(R)} different files ran, many of them variants of the same town. In {loops} of them water runs in a loop at some hour. With one-hour steps, {WORD[len(hit)]} then hold at least 0.1% too much water. In {WORD[len(top)]} of these the ages come out at least 1% too high. In the other two the age says nothing: one run stops after 27 hours, and in one no fresh water arrives.</p><p>Most files ask for steps of five or six minutes. The average is then at most {short:.1f}% too high, but single taps are further off. In Kentucky 10, with the five-minute steps of its file, 98 of 871 taps come out more than 10% too old. One says 24.1 hours instead of 13.6. Two of the {WORD[len(top)]} ask for long steps. EXNET comes out {off(top[0],'file_step'):.0f}% too high and Kentucky 5 {off(next(r for r in top if 'ky5' in r['file']),'file_step'):.0f}%.</p><p>Repaired, all {WORD[len(top)]} give the one-minute answer within 0.3%, even with one-hour steps.</p>"""
row=lambda r:(NAME[os.path.basename(r['file'])[:-4]],X(r,'extra_water_percent_1h'),off(r,'1h'),max(0,off(r,'file_step')),say(step(r)),'15 min' if '8_Yoo' in r['file'] else '')
T['SCANT']='<table><thead><tr><th>Network</th><th>Extra water, one-hour steps</th><th>Ages too high, one-hour steps</th><th>Ages too high, step in the file</th></tr></thead><tbody>'+''.join(f'<tr><td>{n}</td><td>{w:.0f}%</td><td class="{"bad" if a>=10 else ""}">{a:.1f}%{"<span class=u>"+cut+" is its longest</span>" if cut else ""}</td><td class="{"bad" if b>=10 else ""}">{b:.1f}%<span class="u">{s}</span></td></tr>' for n,w,a,b,s,cut in map(row,top))+'</tbody></table>'

# Chlorine in Kentucky 5: study/scan.c with the argument chlorine
T['CHLOR']="I gave Kentucky 5 water with 1 mg/L of chlorine at the source and a decay of 0.5 per day. With the 30-minute steps of its file EPANET leaves 0.55 mg/L at the taps on average. Repaired, it leaves 0.63, and so does EPANET with one-minute steps. Someone who trusts the first number could add chlorine that is not needed."
json.dump(T,open('text.json','w'),indent=1)
