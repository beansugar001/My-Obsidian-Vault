from pathlib import Path as P
import sys,json,struct,statistics,csv,hashlib
b=P(__file__).resolve().parent
r=P('D:/Temp/GSM16/gsm/board_runs')/sys.argv[1]
d=r/'cold_raw_sba_v2'
j=json.loads((r/'measurement_gsm_raw_sba.json').read_text())
assert j['startup_image_match'] and j['dual_read_match'] and j['entry_valid'] and j['magic_ok'] and j['delta_ok'] and j['seq_match'] and j['park_addr_ok']
assert j['raw_sba_meta']['dmi_audit']['zero_resumereq_verified']
assert int(j['raw_sba_meta']['raw_ra'],16)==int(j['park_addr'],16)
assert j['stage']==3 and j['param_size']==50 and j['rounds_done']==j['rounds_target']==8 and int(j['result_word'],16)==1
it=struct.unpack('<1600I',(d/'iters.bin').read_bytes())
ex=j['raw_ex_words_u32']
def fnv(data):
 h=2166136261
 for x in data:h=((h^x)*16777619)&0xffffffff
 return h
res=[]
with (b/'per_frame.csv').open('w',newline='') as f:
 c=csv.writer(f);c.writerow(['task','round','frame','cycles','fnv','ref','match'])
 for i,(k,fil,n,p) in enumerate([('enc','enc_gsm',33,260000),('dec','dec_pcm',320,220000)]):
  ref=(b/('lib22_50f_'+fil+'.bin')).read_bytes()
  assert len(ref)==n*50 and ref==(d/(k+'.bin')).read_bytes()[:n*50]
  cyc=it[i*800:i*800+800:2];hs=it[i*800+1:i*800+800:2]
  assert min(cyc)>0 and ex[4*i:4*i+3]==[sum(cyc),hs[-1],400]
  for z,h in enumerate(hs):
   a=z%50*n;g=fnv(ref[a:a+n])
   c.writerow([k,z//50+1,z%50+1,cyc[z],hex(h),hex(g),h==g])
   assert h==g
  avg=statistics.mean(cyc)
  res.append(dict(mode=k,total=sum(cyc),mean=avg,paper=p,percent=(avg/p-1)*100,min=min(cyc),max=max(cyc),rounds=[sum(cyc[j:j+50]) for j in range(0,400,50)],nominal_fps=16e6/avg))
print(res)
assert j['cyc_delta']>sum(x['total'] for x in res)
assert (r/'restore_completed.json').exists() and not (r/'restore_pending.json').exists()
rb=(r/'restore/restored_image/readback.bin').read_bytes()
assert len(rb)==65536 and rb==(r/'preflight_flash/readback.bin').read_bytes() and hashlib.sha256(rb).hexdigest()=='08e4c87c985e56ce9beb09fd967dd7b4ad3b602dcd62f3a4a1002c64ddb4098a'
(b/'verified.json').write_text(json.dumps(res,indent=2))
