"""R14 portable XSim runner, Windows and Linux. Only standard library required."""
import argparse, contextlib, csv, hashlib, io, json, os, re, shutil, subprocess, sys, threading, time, zipfile
from pathlib import Path
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
import env_check
from audit import validate,require
ROOT=Path(__file__).resolve().parents[2]
WORK=ROOT/'work'
PACK=(ROOT/'config/package.txt').read_text().strip()
TASKS=json.loads((ROOT/'config/tasks.json').read_text(encoding='utf8'))
FILES=['x.f','e.f','go.f','compile.txt','elab.txt','run.txt','ram.txt','passes.txt','env.json','commands.txt']
GUARD=threading.Lock()
def sha(data):
    return hashlib.sha256(data).hexdigest()
def stamp():
    return datetime.now().strftime('%Y%m%d_%H%M%S_%f')
def save(f,data):
    f.parent.mkdir(parents=True,exist_ok=True)
    tmp=f.with_suffix(f.suffix+'.tmp')
    tmp.write_bytes(data)
    tmp.replace(f)
def encode(obj):
    return json.dumps(obj,indent=2,ensure_ascii=False).encode('utf8')
def csvdata(rows):
    out=io.StringIO()
    keys=list(dict.fromkeys(k for row in rows for k in row))
    w=csv.DictWriter(out,keys)
    w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode('utf-8-sig')
@contextlib.contextmanager
def lock():
    f=(WORK/'dispatch.lock').open('a+b')
    try:
        try:
            f.seek(0)
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:
            raise RuntimeError('Existing run is active. Use 05_STATUS.')
        yield
    finally:
        f.close()

def folder(t,mode):
    return WORK/mode/'runs'/t['id']
def inventory():
    return (ROOT/'SHA256SUMS.txt').read_bytes()
def flags(t):
    return ' '.join('-d '+x+'=1' for x in t['defs'])
def prepare(t,mode,d):
    cfg=t[mode]
    rtl=ROOT/'engine/rtl'
    names=[p.name for p in sorted(rtl.glob('*.v')) if p.name!='defines.v']
    files=[ROOT/'engine/table08/tb_bench.v']+[rtl/name for name in names]
    x='-i "'+rtl.as_posix()+'" '+flags(t)+' '+' '.join('"'+p.as_posix()+'"' for p in files)
    (d/'x.f').write_text(x+'\n',encoding='utf8')
    (d/'e.f').write_text('d3 -relax -debug typical -s SNAP\n')
    rom=cfg['img']+'.hex'
    shutil.copyfile(ROOT/'engine/table08/images'/rom,d/rom)
    (d/'go.f').write_text('SNAP -testplusarg ROM=%s -testplusarg PARK=%x -testplusarg BOOT=0 -runall\n'%(rom,cfg['park']))
def check(t,mode,fetch):
    cfg=t[mode]
    image=cfg['img']+'.hex'
    require(fetch(image)==(ROOT/'engine/table08/images'/image).read_bytes(),'ROM mismatch')
    cmd=fetch('x.f').decode()
    require(re.findall(r'-d (\w+)=1',cmd)==t['defs'],'compile options')
    require(fetch('go.f').decode().strip()=='SNAP -testplusarg ROM=%s -testplusarg PARK=%x -testplusarg BOOT=0 -runall'%(image,cfg['park']),'run flags')
    for name in ('compile.txt','elab.txt'):
        txt=fetch(name).decode(errors='replace')
        require(txt and not re.search(r'^(?:ERROR:|FATAL:)|10-3091.*qtag',txt,re.M|re.I),'compiler: '+name)
    ram=b''.join(int(x,16).to_bytes(4,'little') for x in fetch('ram.txt').split())
    return validate(t,mode,ram,fetch('run.txt').decode(errors='replace'),fetch('passes.txt').decode())
def evidence(t,mode,d):
    files=FILES+[t[mode]['img']+'.hex']
    return {name:sha((d/name).read_bytes()) for name in files}
def review(t,mode):
    d=folder(t,mode)
    if not d.exists():return dict(status='PENDING')
    try:
        marker=json.loads((d/'status.json').read_bytes())
        if marker['status']!='PASS':return marker
        require(marker['inputs']==sha(inventory()),'different inputs')
        require(marker['files']==evidence(t,mode,d),'modified evidence')
        rows=check(t,mode,lambda f:(d/f).read_bytes())
        return dict(marker,rows=rows)
    except Exception as exc:
        return dict(status='INCOMPLETE',note=str(exc))
def status(mode):
    state={t['id']:review(t,mode) for t in TASKS if mode in t}
    save(WORK/mode/'state.json',encode(state))
    return state
def command(d,env,tool,args,log):
    with (d/'commands.txt').open('a',encoding='utf8') as f:
        print(datetime.now().isoformat(),tool,*args,file=f)
    temp=d/'tmp'
    temp.mkdir(exist_ok=True)
    child=dict(os.environ,TMP=str(temp),TEMP=str(temp),TMPDIR=str(temp))
    with (d/log).open('wb') as f:
        with subprocess.Popen([env['tools'][tool],*args],cwd=d,env=child,stdout=f,stderr=subprocess.STDOUT) as proc:
            while True:
                try:
                    rc=proc.wait(timeout=60)
                    break
                except subprocess.TimeoutExpired:
                    print(datetime.now().isoformat(),d.name,tool,'active PID',proc.pid,'log bytes',f.tell(),flush=True)
    require(rc==0,tool+' exited '+str(rc)+' see '+log)
def one(t,mode,env):
    d=folder(t,mode)
    old=review(t,mode)
    if old['status']=='PASS':
        print(mode,t['id'],'validated, skipping')
        return True
    if d.exists():
        hist=WORK/'history'/stamp()/mode/t['id']
        hist.parent.mkdir(parents=True,exist_ok=True)
        d.rename(hist)
    d.mkdir(exist_ok=True,parents=True)
    start=time.monotonic()
    marker=dict(status='RUNNING',started=stamp(),inputs=sha(inventory()))
    save(d/'status.json',encode(marker))
    print(mode,t['id'],'running',flush=True)
    try:
        require(shutil.disk_usage(ROOT).free>=2*1024**3,'low disk')
        save(d/'env.json',encode(env))
        prepare(t,mode,d)
        for tool,config,log in [('xvlog','x.f','compile.txt'),('xelab','e.f','elab.txt'),('xsim','go.f','run.txt')]:
            command(d,env,tool,['-f',config],log)
        check(t,mode,lambda f:(d/f).read_bytes())
        marker.update(status='PASS',files=evidence(t,mode,d))
    except Exception as exc:
        marker.update(status='FAILED',note=str(exc))
    marker.update(seconds=round(time.monotonic()-start,2))
    save(d/'status.json',encode(marker))
    with GUARD:
        status(mode)
        print(mode,t['id'],marker['status'],marker.get('note',''),flush=True)
    return marker['status']=='PASS'

def compare(rows):
    pairs=[]
    for r in rows:
        name=r['task']
        base=None
        if name.startswith('A'):base='A0'+name[-1]
        if name.startswith('S'):base='S13_'+name.split('_')[1]
        if name=='POP_BF':base='POP_B2'
        if name=='F_B3':base='F_B1'
        if name==base:continue
        for b in rows:
            if b['stage']==r['stage'] and b['task']==base and b['item']==r['item']:
                pairs.append(dict(stage=r['stage'],item=r['item'],baseline=base,variant=name,
                    base_cycles=b['cycles'],cycles=r['cycles'],saving_pct=100*(1-r['cycles']/b['cycles'])))
    return pairs

def collect(problem=''):
    states={mode:status(mode) for mode in ['smoke','formal']}
    ok=lambda mode:all(s['status']=='PASS' for s in states[mode].values())
    outcome='INCOMPLETE'
    if problem:outcome='FAILED'
    elif ok('smoke'):
        if ok('formal'):outcome='FULL_DONE'
        elif all(s['status']=='PENDING' for s in states['formal'].values()):outcome='SMOKE_ONLY'
    synth=WORK/'synthesis'/'status.json'
    if outcome=='FULL_DONE' and PACK=='R14B' and (not synth.exists() or json.loads(synth.read_bytes()).get('status')!='PASS'):
        outcome='SIM_DONE_SYNTH_INCOMPLETE'
    summary=dict(package=PACK,status=outcome,error=problem,inputs=sha(inventory()),
                 synthesis=json.loads(synth.read_bytes()) if synth.exists() else 'NOT_RUN',states=states)
    rows=[row for st in states.values() for r in st.values() for row in r.get('rows',[])]
    dest=ROOT/'RETURN'/('RETURN_'+PACK+'_'+outcome+'_'+stamp()+'.zip')
    dest.parent.mkdir(exist_ok=True)
    data={'summary.json':encode(summary),'metrics.csv':csvdata(rows),'comparison.csv':csvdata(compare(rows)),
          'inputs.txt':inventory(),'tasks.json':(ROOT/'config/tasks.json').read_bytes()}
    for f in WORK.rglob('*'):
        if f.is_file() and not {'tmp','xsim.dir','.Xil'}&set(f.relative_to(WORK).parts) and f.suffix.lower() in {'.json','.txt','.log','.rpt','.csv','.hex','.f','.jou'}:
            data[f.relative_to(ROOT).as_posix()]=f.read_bytes()
    data['SHA256SUMS.txt']=''.join(sha(v)+'  '+k+'\n' for k,v in data.items()).encode()
    temp=dest.with_suffix('.tmp')
    with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED) as z:
        for name,raw in data.items():z.writestr(dest.stem+'/'+name,raw)
    with zipfile.ZipFile(temp) as z:require(z.testzip() is None,'zip CRC error')
    temp.replace(dest)
    print('SEND THIS ZIP:',dest,flush=True)
    return outcome

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--mode',choices=['start','recover','smoke','collect','status','manual','synth','prepare','import'],required=True)
    parser.add_argument('--task')
    parser.add_argument('--stage',choices=['formal','smoke'],default='formal')
    args=parser.parse_args()
    WORK.mkdir(exist_ok=True)
    if args.mode=='synth' and PACK=='R14C':
        parser.error('No synthesis in R14C')
    if args.mode=='status':
        for stage in ['smoke','formal']:
            for t in TASKS:
                if stage not in t:continue
                d=folder(t,stage)
                marker=review(t,stage)
                log=d/'run.txt'
                tail=log.read_text(errors='ignore').splitlines()[-1:] if log.exists() else []
                print(stage,t['id'],marker['status'],marker.get('note',''),*tail)
        return 0
    with lock():
        try:
            env=env_check.collect_env_info()
            save(WORK/'environment.json',encode(env))
            require(env['sha256_check']['ok'],'package hash failed')
            require(set((ROOT/'engine/rtl').glob('*.v'))=={ROOT/row[66:] for row in inventory().decode().splitlines() if row[66:].startswith('engine/rtl/') and row.endswith('.v')},'unexpected RTL')
            if args.mode=='collect':
                collect()
                return 0
            require(ROOT.as_posix().isascii() and not re.search(r'[\s&%()!^]',ROOT.as_posix()),'extract to a short ASCII path, no spaces')
            require(env['vivado_ready'] and env['disk_free_gb']>=2,'check Vivado PATH and disk >= 2 GiB')
            if args.mode in ('prepare','import'):
                t=next(t for t in TASKS if t['id']==args.task and args.stage in t)
                d=WORK/'manual'/args.stage/t['id']
                if args.mode=='prepare':
                    d.mkdir(parents=True,exist_ok=False)
                    prepare(t,args.stage,d)
                    save(d/'env.json',encode(env))
                    save(d/'commands.txt',b'xvlog -f x.f\nxelab -f e.f\nxsim -f go.f\n')
                    print(d)
                else:
                    check(t,args.stage,lambda f:(d/f).read_bytes())
                    run=folder(t,args.stage)
                    require(not run.exists(),'manual import needs an unused run folder')
                    marker=dict(status='PASS',inputs=sha(inventory()),files=evidence(t,args.stage,d),manual=True)
                    save(d/'status.json',encode(marker))
                    run.parent.mkdir(exist_ok=True,parents=True)
                    d.rename(run)
                    status(args.stage)
                    print('manual evidence PASS')
                return 0
            if args.mode=='manual':
                t=next(t for t in TASKS if t['id']==args.task and args.stage in t)
                ok=one(t,args.stage,env)
                if not ok:collect('manual task failed')
                return 0 if ok else 1
            count=min(2,int(os.getenv('CY63300_MAX_WORKERS','2')),max(1,int(env['ram_avail_gb']/2)),max(1,env['cpu_count']//2))
            require(count>=1,'invalid workers')
            if args.mode!='synth':
                for stage in (['smoke'] if args.mode=='smoke' else ['smoke','formal']):
                    selected=[t for t in TASKS if stage in t]
                    with ThreadPoolExecutor(count) as pool:
                        results=list(pool.map(lambda t:one(t,stage,env),selected))
                    require(all(results),stage+' checks failed')
            if (PACK=='R14B' and args.mode in ('start','recover','synth')) or (PACK=='R14A' and args.mode=='synth'):
                from resource_run import synthesize
                if not synthesize(ROOT,env,command):
                    print('Resource reports incomplete. See work/synthesis/status.json')
                    collect()
                    return 3
            result=collect()
            return 0 if result=='FULL_DONE' or args.mode in ('smoke','synth') else 1
        except Exception as exc:
            print('FAILED',exc)
            collect(str(exc))
            return 2

if __name__=='__main__':
    sys.exit(main())
