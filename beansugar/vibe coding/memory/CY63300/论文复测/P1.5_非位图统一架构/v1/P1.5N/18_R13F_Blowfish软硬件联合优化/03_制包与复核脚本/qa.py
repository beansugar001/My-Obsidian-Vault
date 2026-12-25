import os,sys,subprocess,json,hashlib,zipfile,traceback
from pathlib import Path
def checksum(data):return hashlib.sha256(data).hexdigest()
def checkzip(z,folder):
    assert z.testzip() is None
    names=z.namelist()
    assert len(names)==len(set(names))
    prefix=folder+'/'
    manifest=prefix+'SHA256SUMS.txt'
    expected={manifest}
    for line in z.read(manifest).decode().splitlines():
        h,name=line.split('  ',1)
        assert checksum(z.read(prefix+name))==h,name
        expected.add(prefix+name)
    assert expected==set(names),set(names)^expected
def runpkg(pkg):
    zipname=next(base.glob(pkg+'_*.zip'))
    d=qa/pkg
    with zipfile.ZipFile(zipname) as z:
        checkzip(z,pkg)
        if d.exists():
            assert '--resume-diagnostic' in sys.argv
            assert not (d/'RETURN').exists() and not (d/'work'/pkg/'formal').exists()
            for filename in z.namelist():
                assert (qa/filename).read_bytes()==z.read(filename)
            first=qa/(pkg+'_02_SMOKE.log')
            if first.exists():
                first.rename(qa/(pkg+'_02_SMOKE_interrupted.log'))
        else:
            z.extractall(qa)
    tmp=d/'work/temp'
    tmp.mkdir(parents=True,exist_ok=True)
    env=dict(os.environ,TEMP=str(tmp),TMP=str(tmp),TMPDIR=str(tmp),R6_BATCH='1',PYTHONUTF8='1',
             CY63300_MAX_WORKERS='2',RISCV_PREFIX='D:/project/tools/xpack-riscv-none-embed-gcc-8.3.0-2.3/bin/riscv-none-embed-')
    def run(tag,cmd):
        log=qa/(pkg+'_'+tag+'.log')
        if log.exists():log=qa/(pkg+'_'+tag+'_repeat.log')
        print(pkg,tag,flush=True)
        with log.open('wb') as out:
            rc=subprocess.call(cmd,cwd=d,stdout=out,stderr=subprocess.STDOUT,env=env)
        txt=log.read_text(encoding='utf8',errors='replace')
        print(txt[-430:],flush=True)
        assert rc==0,(tag,rc)
        return txt
    def bat(tag):return run(tag,['cmd.exe','/d','/c',tag+'.cmd'])
    bat('02_SMOKE')
    bat('05_STATUS')
    bat('04_COLLECT')
    count=json.loads((d/'config/tasks.json').read_text(encoding='utf8'))['total_tasks']
    assert bat('02_SMOKE').count('checked, skipping')==count
    run('rebuild',[sys.executable,'-B','rebuild.py'])
    tasks=json.loads((d/'config/tasks.json').read_text(encoding='utf8'))['tasks']
    for t in tasks:
        tid=t['id']
        f=Path(run(tid,[sys.executable,'-B','manual.py',tid,'full']).strip().splitlines()[-1])
        g=(f/'go.f').read_text()
        assert '/'+tid+'.hex' in g and '_diag' not in g and '-runall' in g
    files=sorted((d/'RETURN').glob('*.zip'))
    assert len(files)==3
    for file in files:
        with zipfile.ZipFile(file) as z:
            checkzip(z,file.stem)
            m=json.loads(z.read(file.stem+'/summary.json'))
            assert m['status']=='SMOKE_ONLY' and len(m['rows'])==count and all(r['status']=='PASS' for r in m['rows'])
            assert [(a['对照'],a['实验']) for a in m['comparison']]==[pair for pair in [('B0','B1'),('B0','B2'),('B1','B3'),('B2','B3')] for _ in range(2)]
    print(pkg,'PASS',checksum(zipname.read_bytes()),flush=True)
if __name__=='__main__':
    base=Path(sys.argv[1]).resolve()
    qa=base/'qa'
    qa.mkdir(exist_ok=True)
    failed=[]
    for p in [a for a in sys.argv[2:] if a!='--resume-diagnostic'] or ['R13F']:
        try:runpkg(p)
        except Exception:
            failed.append(p)
            (qa/(p+'_errors.log')).write_text(traceback.format_exc(),encoding='utf8')
            traceback.print_exc()
    if failed:sys.exit(str(failed))
