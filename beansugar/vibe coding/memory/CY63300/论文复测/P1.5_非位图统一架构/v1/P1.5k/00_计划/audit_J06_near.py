from pathlib import Path
import csv, re, json, hashlib
from collections import Counter
s=Path('D:/CY_SIM/P15j')
out=Path(__file__).resolve().parent
data={}
hashes={}
def record(p):
    hashes[str(p.relative_to(s))]=hashlib.sha256(p.read_bytes()).hexdigest()
    return p
for k in [1,2,3]:
    p=record(s/f'08_screening/sims/J06_FREE_FULL_TX/ops_m{k}.csv')
    with p.open(encoding='utf-8-sig') as f:
        rows=[r for r in csv.DictReader(f) if r['in_region']==r['is_alloc']=='1']
    assert len(rows)==2046 and all(int(r['failed'])==0 and int(r['q_before'])==8 for r in rows)
    assert Counter(int(r['live_before']) for r in rows)=={245:682,246:682,247:682}
    g=lambda name:[int(r[name]) for r in rows]
    data['J09_m'+str(k)]={'n':len(rows),'groups_mean':sum(g('groups'))/len(rows),'ex_mean':sum(g('ex_lat'))/len(rows),'slot_range':[min(g('slot')),max(g('slot'))],'selection_edges':dict(Counter(int(r['first_hit'])-int(r['start_cyc']) for r in rows)),'ex_hist':dict(Counter(g('ex_lat')))}
q=s/'09_full_scale/J06_FREE_FULL_TX/J10_TableIV'
for f in ['work_v2_r3/x.f','work_v2_r3/rtl/hat_core_param.v','fw_build_v2/t4v2_r3.dis','fw_build_v2/build_t4v2_r3.log']:record(q/f)
p=record(q/'work_v2_r3/run_v2_r3.txt')
lines=[x for x in p.read_text().splitlines() if x.startswith('REGION_END')]
assert len(lines)==1
v={k:int(a) for k,a in re.findall(r'(\w+)=(\d+)',lines[0])}
n=v['mbox2']
assert n==v['d_alloc']==v['d_free']==99999 and v['d_fault']==v['d_trap']==0
data['J10_r3']={'n':n,'batch_n':n//3,'raw_per_batch':v['mbox0']/(n//3),'empty_per_batch':v['mbox1']/(n//3),'net_per_alloc':(v['mbox0']-v['mbox1'])/n,'paired_stall_per_alloc':v['d_sec_stall']/n,'region':v}
data['input_sha256']=hashes
(out/'J06_near_full_audit.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
print(data['J09_m2'],data['J10_r3']['net_per_alloc'])
