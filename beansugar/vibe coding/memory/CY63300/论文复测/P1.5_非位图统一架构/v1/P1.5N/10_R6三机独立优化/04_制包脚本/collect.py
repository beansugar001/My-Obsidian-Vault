import csv,hashlib,io,json,os,re,zipfile
from pathlib import Path
from datetime import datetime
from fractions import Fraction
import audit,validators
ROOT=Path(__file__).resolve().parents[2]
def digest(b):return hashlib.sha256(b).hexdigest()
def sha256_file(p):return digest(p.read_bytes())
def js(p):return json.loads(p.read_text(encoding="utf8"))
def encode(d):return (json.dumps(d,ensure_ascii=False,indent=2)+"\n").encode()
def spreadsheet(rows):
    w=io.StringIO()
    if rows:
        table=csv.DictWriter(w,list(dict.fromkeys(k for row in rows for k in row)))
        table.writeheader()
        table.writerows(rows)
    return w.getvalue().encode('utf-8-sig')

def replay(task,folder,diag,record):
    t=dict(task,**task['diagnostic']) if diag else task
    d=folder/'runs'/t['id']
    for k in ('run.txt','ram.txt','go.f','x.f','e.f','compile.txt','elab.txt'):
        name='runs/'+t['id']+'/'+k
        if sha256_file(folder/name)!=record['evidence'].get(name):raise ValueError('changed '+name)
    txt=(d/'run.txt').read_text(encoding='utf8',errors='replace')
    args=re.findall(r'-testplusarg\s+([^\s]+)',txt)
    if len(args)!=3 or 'BOOT=0' not in args or 'PARK=%x'%t['park'] not in args or not any(x.startswith('ROM=') and x.endswith('/images/'+t['img']+'.hex') for x in args):
        raise ValueError('wrong workload or address')
    if ('R6_POP=1' in (d/'x.f').read_text(encoding='utf8'))!=t['pop']:raise ValueError('RTL macro')
    if re.search(r'^(ERROR:|Fatal:|SIM_TIMEOUT|SIM_FAIL|ABORT:)',txt,re.M):raise ValueError('simulation failure')
    r=validators.validate_bench(txt,t,False)
    if not r['func_pass']:raise ValueError(r['note'])
    audit.bench(r,t,txt,d,diag)
    if r['details']!=record['details']:raise ValueError('saved result differs from raw evidence')
    return r

def collect(group,tasks,issue=''):
    base=ROOT/'work'/group
    rows=[]; results=[]; comparisons=[]
    identity=sha256_file(ROOT/'SHA256SUMS.txt')
    archive={'inputs.txt':(ROOT/'SHA256SUMS.txt').read_bytes(),'tasks.json':encode(tasks),'server.json':(ROOT/'config/server.json').read_bytes()}
    by_stage={}
    for stage in ('smoke','formal'):
        folder=base/stage
        sp=folder/'state.json'
        if not sp.exists():continue
        state=js(sp)
        if state.get('inputs')!=identity:raise ValueError("different input package")
        stats={}; by_stage[stage]=stats
        for t in tasks:
            tid=t['id']
            r=state['tasks'].get(tid,dict(status='INCOMPLETE',note='not run'))
            s=r['status'];note=r.get('note','')
            if s=='PASS':
                try:
                    verified=replay(t,folder,stage=='smoke',r)
                    stats[tid]=verified['details']['items']
                    for item in stats[tid]:results.append(dict(task=tid,**item))
                except Exception as exc:
                    s='FAIL';note=str(exc)
            rows.append(dict(stage=stage,task=tid,status=s,note=note,seconds=r.get('wall_sec','')))
        if len(stats)==2:
            a,b=tasks
            for left,right in zip(stats[a['id']],stats[b['id']]):
                if left['item']!=right['item'] or left['units']!=right['units']:raise ValueError("inconsistent inputs")
                x,y=left['cycles'],right['cycles']
                comparisons.append(dict(阶段=stage,项目={1:'CRC32',7:'Bitcount',13:'ADPCM编码',14:'ADPCM解码'}[left['item']],
                    原版=a['id'],候选=b['id'],工作量=left['units'],原版总周期=x,候选总周期=y,
                    周期减少百分比=round(float(100*Fraction(x-y,x)),6),论文单位周期=left['paper_cyc'],
                    原版单位周期=round(x/left['units'],8),候选单位周期=round(y/right['units'],8),
                    候选周期偏差百分比=right['diff_pct'],论文速率=right['paper_perf'],
                    原版折算速率=left['perf_16mhz'],候选折算速率=right['perf_16mhz'],速率单位=right['perf_unit'],
                    候选速率偏差百分比=right['rate_diff_pct'],双指标验收=('仅诊断' if stage=='smoke' else '达标' if right['both_in5'] else '未达标')))
    if issue or any(x['status']=='FAIL' for x in rows):status='FAILED'
    elif not rows or any(x['status']!='PASS' for x in rows):status='INCOMPLETE'
    elif 'formal' in by_stage and len(by_stage.get('smoke',{}))==2:status='FULL_DONE'
    elif 'formal' in by_stage:status='INCOMPLETE'
    else:status='SMOKE_ONLY'
    summary=dict(package=group,input_sha256=identity,status=status,error=issue,rows=rows,comparison=comparisons)
    archive.update({'summary.json':encode(summary),'summary.csv':spreadsheet(rows),'metrics.csv':spreadsheet(results),'comparison.csv':spreadsheet(comparisons)})
    for p in sorted(base.rglob('*')):
        if p.is_file() and 'temp' not in p.parts and 'xsim.dir' not in p.parts and p.name!='run.lock' and p.suffix.lower() not in ('.wdb','.sdb','.dll','.exe','.rlx'):
            archive['work/'+p.relative_to(base).as_posix()]=p.read_bytes()
    archive['SHA256SUMS.txt']=''.join(digest(data)+'  '+name+'\n' for name,data in archive.items()).encode()
    ret=ROOT/'RETURN';ret.mkdir(exist_ok=True)
    dest=ret/('RETURN_'+group+'_'+status+'_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.zip')
    tmp=dest.with_suffix('.tmp')
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        for name,data in archive.items():z.writestr(dest.stem+'/'+name,data)
    with zipfile.ZipFile(tmp) as z:
        if z.testzip()!=None:raise ValueError('CRC')
        for name,data in archive.items():
            if data!=z.read(dest.stem+'/'+name):raise ValueError('invalid return '+name)
    os.replace(tmp,dest)
    print('SEND THIS ZIP:',dest,flush=True)
    return status
