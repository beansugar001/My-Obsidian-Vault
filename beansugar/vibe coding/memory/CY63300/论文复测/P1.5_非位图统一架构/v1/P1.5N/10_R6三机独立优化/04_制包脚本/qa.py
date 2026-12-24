import sys,json,os,subprocess as sp,zipfile,hashlib,concurrent.futures as futures
from pathlib import Path
src=Path(__file__).resolve().parent/sys.argv[2]
d=Path(sys.argv[1])/sys.argv[2]
d.mkdir(parents=True)
def call(p,args,name):
    tmp=p.parent/(p.name+'_temp')
    tmp.mkdir(exist_ok=True)
    env=dict(os.environ,TMP=str(tmp),TEMP=str(tmp),TMPDIR=str(tmp),VIVADO_BIN=r'D:\Xilinx\Vivado\2022.2\bin',R6_BATCH='1')
    with (p.parent/(p.name+'_'+name+'.log')).open('wb') as f:
        r=sp.run(['cmd.exe','/d','/c',*args],cwd=p,env=env,stdout=f,stderr=sp.STDOUT)
    print(p.name,name,r.returncode,flush=True)
    return r.returncode
def qa(arc):
    with zipfile.ZipFile(arc) as z:
        assert z.testzip() is None
        z.extractall(d)
    p=d/arc.name[:3]
    rc=call(p,['02_SMOKE.cmd'],'smoke')
    if rc:return rc
    assert not (p/'work'/p.name/'formal').exists()
    assert call(p,['02_SMOKE.cmd'],'recheck')==0
    assert call(p,['04_COLLECT.cmd'],'collect')==0
    assert call(p,['05_STATUS.cmd'],'status')==0
    for t in json.loads((p/'config/tasks.json').read_text(encoding='utf8'))['tasks']:
        assert call(p,['python','-B','manual.py',t['id'],'full'],'manual_'+t['id'])==0
        dr=next((p/'manual').glob(t['id']+'_full_*/runs/'+t['id']))
        assert '/images/'+t['id']+'.hex' in (dr/'go.f').read_text()
        assert ('R6_POP=1' in (dr/'x.f').read_text())==t['pop']
    return 0
with futures.ThreadPoolExecutor(max_workers=2) as pool:
    results=list(pool.map(qa,sorted(src.glob('*.zip'),key=lambda p:p.name[2]!='B')))
if any(results):sys.exit(1)
