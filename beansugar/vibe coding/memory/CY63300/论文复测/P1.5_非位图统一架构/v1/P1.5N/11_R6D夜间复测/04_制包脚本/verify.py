import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from unittest.mock import patch
import zipfile

qa = Path('D:/CY_SIM/R6D_QA/v3')
pkg = qa/'R6D'
sim = Path('D:/sim')
build = Path('D:/CY_SIM/R6D_build/v2')
sys.path.insert(0,str(pkg))
import night

def digest(data):
    return hashlib.sha256(data).hexdigest()

def verify_archive(archive, source=None):
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        assert len(z.namelist()) == len(set(z.namelist()))
        manifest = 'R6D/SHA256SUMS.txt' if source else 'SHA256SUMS.txt'
        expected = {manifest}
        for line in z.read(manifest).decode().splitlines():
            h, name = line.split('  ',1)
            key = 'R6D/'+name if source else name
            assert digest(z.read(key)) == h
            expected.add(key)
        assert expected == set(z.namelist())
        if source:
            for key in expected:
                assert z.read(key) == (source/key).read_bytes()
            return
        data = json.loads(z.read('summary.json'))
        assert data == night.report()
        assert data['status']=='SMOKE_ONLY' and data['full']==0
        rows = list(csv.DictReader(io.StringIO(z.read('metrics.csv').decode('utf-8-sig'))))
        assert len(rows)==22 and all(r['scope']=='DIAG' and not r['both_in5'] for r in rows)
        for t in night.tasks:
            d = 'work/smoke/runs/'+t['id']+'/'
            for name in ('run.txt','record.json','ram.txt','per_call.csv','go.f','compile.txt','elab.txt'):
                assert z.read(d+name)==(pkg/d/name).read_bytes()
        print(archive.name,'CRC/SHA/DIAG 22 OK')

def dry():
    # Execute real coordination code, intercept both simulator launch boundaries.
    with tempfile.TemporaryDirectory(dir=qa/'tmp') as tmp:
        base=Path(tmp)
        (base/'R6C').mkdir()
        (base/'R6C/01_START.cmd').touch()
        for code,blocked in [(0,None),(3,None),(0,'G1')]:
            phases=[]
            def adpcm(cmd,cwd,env,**kwargs):
                assert cwd==base/'R6C' and cmd[-1]=='01_START.cmd'
                assert env['R6_BATCH']=='1' and env['CY63300_MAX_WORKERS']=='1'
                phases.append('R6C')
                return code
            def wave(seq,stage,workers):
                assert 1<=workers<=2
                phases.append(stage)
                ids=[t['id'] for t in seq]
                if stage=='formal':
                    assert ids==[t['id'] for t in night.tasks if t['id']!=blocked]
                return [name!=blocked for name in ids]
            with patch.object(night,'ROOT',base/'R6D'), patch.object(night,'work',base/'R6D/work'), \
                 patch.object(night.sp,'call',adpcm), patch.object(night,'wave',wave), \
                 patch.object(night,'collect',return_value='FAILED' if blocked else 'FULL_DONE'), \
                 patch.dict(os.environ,CY63300_MAX_WORKERS='8'), patch.object(sys,'argv',['night.py','after']):
                assert night.main()==(3 if code or blocked else 0)
                assert phases==['R6C','smoke','formal']
        print('Dry run: chain, error propagation, filtered queue, concurrency OK')

def verify():
    verify_archive(build/'R6D.zip',qa)
    assert len(night.tasks)==11
    assert night.env_check.verify_sha256sums()['ok']
    assert not (pkg/'work/formal').exists()
    cdir=sim/'R6C'
    if cdir.exists():
        assert not (cdir/'work').exists()
        for line in (cdir/'SHA256SUMS.txt').read_text().splitlines():
            h,name=line.split('  ',1)
            assert digest((cdir/name).read_bytes())==h
    assert 'night.py" after' in (pkg/'00_NIGHT.cmd').read_text()
    returns=list((pkg/'RETURN').glob('*.zip'))
    assert len(returns)>=2
    for z in returns:
        verify_archive(z)
    lanes={speed:[0,0] for speed in (38000,44000,50000)}
    for t in night.tasks:
        key=t['id']
        m=next((pkg/'manual').glob(key+'_full_*/runs/'+key+'/go.f')).read_text()
        assert '/images/'+key+'.hex' in m and '_diag' not in m and '-runall' in m
        d=pkg/'work/smoke/runs'/key
        rec=night.saved(t,'smoke')
        assert rec['status']=='PASS', rec.get('note')
        assert night.saved(t,'formal')['status']=='PENDING'
        cycles=int(re.search(r'BENCH_END cycles=(\d+)',(d/'run.txt').read_text())[1])
        vals=rec['details']['vals']
        scale=t['items'][0][2]/2
        estimate=cycles-vals['M8']+vals['M8']*scale
        for speed,queue in lanes.items():
            queue[queue.index(min(queue))]+=estimate/speed+15
        print(key, 'cycles',cycles,'sec',rec['wall_sec'],'projected Mcycles',round(estimate/1e6,1))
    for speed,queue in lanes.items():
        print('Estimated R6D hours including diagnostics',speed,round((max(queue)+200)/3600,2))
    with patch.object(night,'log'),patch.object(night.runner,'execute_task',side_effect=AssertionError):
        assert all(night.wave(night.tasks,'smoke',2))
    dry()
    print('Verified all 11 records, manual full arguments and resume')

if __name__=='__main__':
    verify()
