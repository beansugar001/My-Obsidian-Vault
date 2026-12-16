from pathlib import Path as P
import json,sys,re,hashlib,zipfile,collections,statistics as st
g=P(sys.argv[1]); sub=lambda i:next(g.glob(f'{i:02}_*'));read=lambda p:p.read_text(encoding='utf-8-sig',errors='replace');js=lambda p:json.loads(read(p))
def digest(f):
 h=hashlib.sha256()
 while b:=f.read(1024*1024):h.update(b)
 return h.hexdigest()
m=js(g/'SHA256校验清单.json')['files']
bad=[];zbad=[]
for k,v in m.items():
 with (g/k).open('rb') as f:
  if digest(f)!=v['sha256']:bad.append(k)
z=zipfile.ZipFile(sub(13)/'完整证据.zip')
vm=js(sub(8)/'vcd_manifest.json')
for k in z.namelist():
 v=m[k] if k in m else vm[P(k).name]
 with z.open(k) as f:
  if digest(f)!=v['sha256']:zbad.append(k)
print('hash',len(m),len(bad),bad[:3],len(z.namelist()),len(zbad),zbad[:4],len(set(m)-set(z.namelist())))
results=[];errs=[]
for i in [5,6,7,9]:
 r=js(next(sub(i).glob('*all.json')))
 for a in (r if isinstance(r,list) else r['runs']):
  if a.get('status')!='OK':continue
  d=sub(i)/P(a['proj_dir']).name
  fit=read(d/'q.fit.summary');sta=read(d/'q.sta.rpt')
  alm,ff=[int(x.replace(',','')) for x in re.findall(r'(?:ALMs\)|registers) : ([\d,]+)',fit)]
  mhz=min(map(float,re.findall(r';\s*([\d.]+) MHz\s*;.*; clk ',sta)),default=None)
  w=re.search(r'Worst-case setup slack is ([-.\d]+)',read(d/'sta.log'))
  wn=min(map(float,re.findall(r'Worst-case setup slack is ([-.\d]+)',read(d/'sta.log'))),default=None)
  hold=min(map(float,re.findall(r'Worst-case hold slack is ([-.\d]+)',read(d/'sta.log'))),default=None)
  mem=re.search(r'; M10K blocks +; ([0-9,]+) /',read(d/'q.fit.rpt'))
  if hold!=a.get('hold_wns_ns') or (mem and int(mem[1])!=a['m10k']):print('hold/mem',d.name,hold,a.get('hold_wns_ns'),mem[1] if mem else '-',a.get('m10k'))
  if (alm,ff,mhz,wn)!=(a['alm'],a['ff'],a['fmax_mhz'],a['setup_wns_ns']):errs.append([d.name,alm,ff,mhz,wn,a['fmax_mhz'],a['setup_wns_ns']])
  results.append((d.name,alm,ff,mhz,wn))
print('fits',len(results),len(errs),errs[:6]);print('seeds',[x for x in results if 'seed' in x[0]])
pw=[];pe=[]
for r in js(sub(8)/'power_energy_all.json')['runs']:
 d=next(sub(6).glob('c??_'+r['ver']))
 p=d/('pow_'+r['tag'])
 txt=read(p.with_suffix('.summary')); mw=float(re.search('Total Thermal Power Dissipation : ([.0-9]+)',txt)[1])
 freq=float(re.search(r'; clk +; ([\d.]+)',read(p.with_suffix('.rpt')).split('Clock Frequency (MHz)')[-1])[1])
 if abs(freq-r['freq_mhz'])>.05 or mw!=r['total_mw'] or 'Confidence : Low' not in txt:pe.append([d.name,p.name,freq,r['freq_mhz'],mw])
 pw.append([r['ver'],r['tag'],mw,freq])
print('power',len(pw),pe)
reg=sub(4)/'rtl_regression_logs';ls=js(reg/'regression_results.json')
for r in ls:assert r['summary'] in read(reg/('sim_'+r['ver']+'_'+r['wl']+'.log'))
print('rtl',len(ls),sum('pass=1' in r['summary'] for r in ls))
print([(r['ver'],r['wl'],r['summary'].split('res=')[-1][:10]) for r in ls if r['ver'] in ['v3','v7','base_clean']])
P('T56review.json').write_text(json.dumps(dict(fits=results,errors=errs,hash_errors=bad,zip_errors=zbad,power=pw,power_errors=pe),indent=2))
