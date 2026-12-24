import sys,os,json,zipfile,subprocess as sp,shutil,time,io,csv,hashlib,traceback,concurrent.futures as futures,threading
from pathlib import Path
from datetime import datetime
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'engine/common'))
import runner,env_check,audit,validators
from guard import exclusive
work=ROOT/'work'
cfg={'task_timeout_sec':None,'min_free_gb':2.0}
tasks=json.loads((ROOT/'config/tasks.json').read_text(encoding='utf8'))['tasks']
dest=Path(r'D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\P1.5_非位图统一架构\v1\P1.5N\11_R6D夜间复测')
def stamp():return datetime.now().strftime('%Y%m%d_%H%M%S_%f')
def sha(data):return hashlib.sha256(data).hexdigest()
def read(p):return p.read_text(encoding='utf8',errors='replace')
def encode(x):return json.dumps(x,ensure_ascii=False,indent=2).encode()
def save(f,x):
    tmp=f.with_suffix('.part')
    tmp.write_bytes(encode(x))
    tmp.replace(f)
def inputs():return sha((ROOT/'SHA256SUMS.txt').read_bytes())
def saved(task,phase):
    tid=task['id']
    d=work/phase/'runs'/tid
    if not (d/'record.json').is_file():return {'status':'PENDING'}
    try:
        r=json.loads(read(d/'record.json'))
        if r['status']!='PASS':return r
        if inputs()!=r['source']:raise ValueError('different build')
        for name in ['go.f','x.f','e.f','compile.txt','elab.txt','run.txt','ram.txt','per_call.csv']:
            if r['evidence'][name]!=sha((d/name).read_bytes()):raise ValueError(name)
        diag=phase=='smoke'
        t=dict(task,**task['diagnostic']) if diag else task
        txt=read(d/'run.txt')
        if '/images/'+t['img']+'.hex' not in txt or ('PARK=%x'%t['park']) not in txt:raise ValueError('arguments')
        check=validators.validate_bench(txt,t,False)
        if not check['func_pass']:raise ValueError(check['note'])
        audit.bench(check,t,txt,d,diag,replay=True)
        if check['details']!=r['details'] or check['within_5pct']!=r['within_5pct']:
            raise ValueError('replayed data mismatch')
        return r
    except Exception as ex:return dict(status='FAIL',note='invalid evidence '+str(ex))
lock=threading.Lock()
def log(*xs):
    with lock:
        line=' '.join([datetime.now().isoformat(timespec='seconds')]+[str(x) for x in xs])
        print(line,flush=True)
        with (work/'events.txt').open('a',encoding='utf8') as f:f.write(line+'\n')
def one(t,stage):
    name=t['id']
    prior=saved(t,stage)
    if prior['status']=='PASS':
        log(stage,name,'verified skip')
        return True
    d=work/stage/'runs'/name
    if d.exists():
        folder=work/'history'/stage/(name+'_'+stamp())
        folder.parent.mkdir(parents=True,exist_ok=True)
        d.rename(folder)
    d.mkdir(parents=True)
    log(stage,name,'START')
    save(d/'record.json',dict(status='RUNNING'))
    try:
        res=runner.execute_task(t,environment['tools'],work/stage,stage=='smoke',cfg)
    except Exception:
        res=dict(status='FAIL',note=traceback.format_exc())
    res.update(source=inputs(),environment=environment,evidence={f.name:sha(f.read_bytes()) for f in d.iterdir() if f.is_file() and f.name!='record.json'})
    save(d/'record.json',res)
    checked=saved(t,stage)
    log(stage,name,checked['status'],checked.get('note',''))
    return checked['status']=='PASS'
def report():
    rows=[];metrics=[]
    for stage in ['smoke','formal']:
        for t in tasks:
            r=saved(t,stage)
            rows.append(dict(phase=stage,variant=t['id'],status=r['status'],wall_sec=r.get('wall_sec'),note=r.get('note','')))
            if r['status']=='PASS':
                for i in r['details']['items']:metrics.append(dict(variant=t['id'],**i))
    failed=any(r['status']=='FAIL' for r in rows)
    smoke=rows[:len(tasks)]
    formal=rows[len(tasks):]
    full=sum(r['status']=='PASS' for r in formal)
    status='INCOMPLETE'
    if failed:
        status='FAILED'
    elif all(r['status']=='PASS' for r in smoke):
        if full==len(tasks):
            status='FULL_DONE'
        elif all(r['status']=='PENDING' for r in formal):
            status='SMOKE_ONLY'
    return dict(status=status,full=full,rows=rows,metrics=metrics,source=inputs())
def csvdata(rows):
    s=io.StringIO()
    if rows:
        w=csv.DictWriter(s,list(rows[0]));w.writeheader();w.writerows(rows)
    return s.getvalue().encode('utf-8-sig')
def collect():
    result=report()
    ret=ROOT/'RETURN'
    ret.mkdir(exist_ok=True)
    f=ret/('RETURN_R6D_'+result['status']+'_'+stamp()+'.zip')
    data={'summary.json':encode(result),'status.csv':csvdata(result['rows']),'metrics.csv':csvdata(result['metrics']),'inputs.txt':(ROOT/'SHA256SUMS.txt').read_bytes(),'tasks.json':(ROOT/'config/tasks.json').read_bytes()}
    for file in work.rglob('*'):
        if file.is_file() and not set(file.parts)&{'xsim.dir','temp'} and file.name!='run.lock' and file.suffix in ['.txt','.json','.csv','.f','.log','.jou']:
            data[file.relative_to(ROOT).as_posix()]=file.read_bytes()
    data['SHA256SUMS.txt']=''.join(sha(x)+'  '+k+'\n' for k,x in data.items()).encode()
    tmp=f.with_suffix('.tmp')
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        for k,x in data.items():z.writestr(k,x)
    with zipfile.ZipFile(tmp) as z:
        if z.testzip() or any(z.read(k)!=x for k,x in data.items()):raise ValueError('return verification')
    tmp.replace(f)
    print(f,flush=True)
    if dest.exists() and ROOT==Path('D:/sim/R6D'):
        out=dest/'03_夜间回传'/f.stem
        out.mkdir(parents=True)
        shutil.copyfile(f,out/f.name)
        if sha((out/f.name).read_bytes())!=sha(f.read_bytes()):raise ValueError('archive copy')
        for name in ['status.csv','metrics.csv','summary.json']:(out/name).write_bytes(data[name])
    return result['status']
def wave(seq,stage,n):
    with futures.ThreadPoolExecutor(max_workers=n) as pool:return list(pool.map(lambda t:one(t,stage),seq))
def main():
    global environment
    mode=sys.argv[1]
    if mode not in ['start','recover','smoke','collect','status','after']:sys.exit(2)
    if mode=='status':
        for row in report()['rows']:print(row)
        return 0
    with exclusive(work):
        environment=env_check.collect_env_info()
        if not environment['sha256_check']['ok']:sys.exit(str(environment['sha256_check']))
        if mode=='collect':collect();return 0
        if not environment['vivado_ready'] or not ROOT.as_posix().isascii() or ' ' in str(ROOT):sys.exit('Check Vivado and short ASCII path')
        n=min(2,runner.resolve_max_workers({'max_workers':2})['effective_max_workers'])
        other=False
        if mode=='after':
            sibling=ROOT.parent/'R6C'
            if not (sibling/'01_START.cmd').exists():sys.exit('Missing R6C')
            before=set((sibling/'RETURN').glob('*.zip'))
            log('Starting R6C ADPCM. See its log in work or run R6C/05_STATUS.cmd.')
            with (work/('R6C_'+stamp()+'.txt')).open('wb') as fp:
                rc=sp.call(['cmd.exe','/d','/c','01_START.cmd'],cwd=sibling,env=dict(os.environ,R6_BATCH='1',CY63300_MAX_WORKERS='1'),stdout=fp,stderr=sp.STDOUT)
            log('R6C exit',rc)
            other=rc!=0
            if dest.exists() and ROOT==Path('D:/sim/R6D'):
                files=sorted(set((sibling/'RETURN').glob('*.zip'))-before)
                if files:
                    target=dest/'03_夜间回传/R6C';target.mkdir(exist_ok=True,parents=True)
                    latest=max(files,key=lambda path:path.stat().st_mtime_ns)
                    shutil.copy2(latest,target/latest.name)
                    if sha(latest.read_bytes())!=sha((target/latest.name).read_bytes()):
                        raise ValueError('R6C archive copy')
                else:
                    log('R6C missing return ZIP')
                    other=True
        try:
            ok=wave(tasks,'smoke',n)
            if mode!='smoke':
                ready=[t for t,v in zip(tasks,ok) if v]
                wave(ready,'formal',n)
        finally:status=collect()
        return 0 if status in (['SMOKE_ONLY','FULL_DONE'] if mode=='smoke' else ['FULL_DONE']) and not other else 3
if __name__=='__main__':sys.exit(main())
