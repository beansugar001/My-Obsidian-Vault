from run import *
out=Path(sys.argv[1]).resolve()
f=out/'negative';f.mkdir(exist_ok=True)
r6=out/'r6'
shutil.copy(r6/'func/ops.txt',f)
# Deliberately corrupt observed outputs in a separate bench copy, not the DUT
s=(r6/'func/bench.sv').read_text().replace('$write("ROW,','if(n==121)begin we=1;ec=0;end\n $write("ROW,')
put(f/'bad.sv',s)
simulate(f,[r6/hat,r6/handler,r6/system,r6/'guard.sv','bad.sv'],'tb_table_x_latency_sys')
seq=generate('func')
log=[line for line in (f/'raw.log').read_text().splitlines() if line.startswith('ROW,')]
assert len(seq)==len(log)
bad={}
for j,line in enumerate(log):
 observed=dict(zip(fields,map(int,line.split(',')[1:])))
 errors=check(observed,seq[j][3])
 if errors:bad[j+1]=errors
assert list(bad)==[121] and set(bad[121])=={'we','ec'}
js(f/'caught.json',bad)
# Small independent diagnostics: original handshake, effect of guard on fixed valid paths
for name in ['h3only','h4only','orig','pair34']:
 p=out/name
 seq=generate('orig')
 obs=[dict(zip(fields,map(int,line.split(',')[1:]))) for line in (p/'raw.log').read_text().splitlines() if line.startswith('ROW,')]
 assert len(seq)==len(obs)
 diffs={i+1:check(o,e[3]) for i,(o,e) in enumerate(zip(obs,seq)) if check(o,e[3])}
 js(p/'audit.json',diffs)
 i=next(iter(diffs),0);put(p/'first.txt','\n'.join(e[0] for e in seq[:i]))
 print(name,len(diffs),i,obs[-1]['valid'],obs[-1]['pulses'],obs[-1]['end']-obs[-1]['start']+1)

