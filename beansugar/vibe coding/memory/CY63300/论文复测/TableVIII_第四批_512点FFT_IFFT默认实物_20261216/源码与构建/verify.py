from pathlib import Path as P
import json,sys,struct,csv,statistics,hashlib
d=P(__file__).resolve().parent
r=P('D:/Temp/FFTboard16/fft/board_runs')/sys.argv[1]
a=r/'cold_raw_sba_v2'
j=json.loads((r/'measurement_fft_raw_sba.json').read_text())
print({k:v for k,v in j.items() if type(v) in (str,int,bool)})
assert (r/'restore_completed.json').exists() and not (r/'restore_pending.json').exists()
assert all(j[k] for k in ['dual_read_match','startup_image_match','magic_ok','entry_valid','delta_ok','seq_match','park_addr_ok'])
assert j['raw_sba_meta']['dmi_audit']['zero_resumereq_verified']
assert int(j['raw_sba_meta']['raw_ra'],16)==int(j['park_addr'],16)
assert j['stage']==3 and j['param_size']==512 and j['rounds_target']==j['rounds_done']==250 and int(j['result_word'],16)==1
ref=(d/'reference.bin').read_bytes()
assert len(ref)==8192 and ref==(a/'outputs.bin').read_bytes()
x=struct.unpack('<1000I',(a/'iters.bin').read_bytes())
ex=j['raw_ex_words_u32']
results=[]
with (d/'cycles.csv').open('w',newline='') as f:
 c=csv.writer(f);c.writerow(['kernel','iteration','cycles','hash'])
 for i,(k,h,p,old) in enumerate([('FFT',0xed5bd70f,110000,91543),('IFFT',0xb8294bb,120000,104827)]):
  cycles=x[500*i:500*i+500:2];hs=x[500*i+1:500*i+500:2]
  assert min(cycles)>0 and set(hs)=={h} and ex[i*4:i*4+3]==[sum(cycles),h,250]
  c.writerows((k,n+1,v,hex(h)) for n,v in enumerate(cycles))
  avg=statistics.mean(cycles)
  results.append(dict(name=k,cycles=avg,total=sum(cycles),minimum=min(cycles),maximum=max(cycles),paper=p,percent=(avg/p-1)*100,prior_rtl=old,hash=hex(h),theoretical_16MHz=16e6/avg))
assert j['cyc_delta']>sum(v['total'] for v in results)
print(results)
(d/'verified.json').write_text(json.dumps(results,indent=2))

