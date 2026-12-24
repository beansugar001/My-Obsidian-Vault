import os,sys,subprocess as sp,zipfile,json
from pathlib import Path
v=sys.argv[1]
src=Path(__file__).parent/v/'R6D.zip'
run_id=sys.argv[2] if len(sys.argv)>2 else Path(v).name
d=Path('D:/CY_SIM/R6D_QA')/run_id
resume='--resume' in sys.argv
d.mkdir(parents=True,exist_ok=resume)
with zipfile.ZipFile(src) as a:
    assert a.testzip() is None
    if resume:
        assert all(a.read(name)==(d/name).read_bytes() for name in a.namelist())
    else:
        a.extractall(d)
p=d/'R6D'
tmp=d/'tmp'
tmp.mkdir(exist_ok=resume)
env=dict(os.environ,TEMP=str(tmp),TMP=str(tmp),TMPDIR=str(tmp),R6_BATCH='1')
def run(cmd,name):
    with (d/(name+'.log')).open('ab') as f:
        rc=sp.call(cmd,cwd=p,env=env,stdout=f,stderr=sp.STDOUT)
    print(name,rc,flush=True)
    return rc
codes=[run(['cmd.exe','/d','/c',name+'.cmd'],name)
       for name in ['02_SMOKE','05_STATUS','04_COLLECT']]
for t in json.loads((p/'config/tasks.json').read_text(encoding='utf8'))['tasks']:
    name=t['id']
    assert run(['python','-B','manual.py',name,'full'],'manual_'+name)==0
    folder=next((p/'manual').glob(name+'_full_*/runs/'+name))
    assert '/images/'+name+'.hex' in (folder/'go.f').read_text()
assert not (p/'work/formal').exists()
assert not any(codes), codes
