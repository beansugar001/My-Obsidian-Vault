"""Recheck extracted inputs and evidence, exercise both dispatch paths without running full jobs."""
import sys,os,json,copy,math,zipfile,hashlib,subprocess,csv,io
from pathlib import Path
from fractions import Fraction
from qa import checkzip

def single(base,name):
    d=base/'qa'/name
    sys.path.insert(0,str(d/'engine/common'))
    import dispatch as dp
    import collector as co
    assert dp.ROOT==d and dp.config['task_timeout_sec'] is None
    tasks=dp.tasks
    assert [t['id'] for t in tasks]==['S4','S5','S6','S7','S8','S9','S10','S11','S12','S13']
    folder=d/'work'/name/'smoke'
    state=dp.load(folder)
    with zipfile.ZipFile(next(base.glob(name+'_*.zip'))) as z:
        checkzip(z,name)
        for entry in z.namelist():
            assert (d.parent/entry).read_bytes()==z.read(entry)
    for task in tasks:
        key=task['id']
        record=state['tasks'][key]
        assert dp.valid(folder,record)
        vals=co.replay(task,folder,True,record)['details']
        for i in vals['items']:
            assert i['both_in5'] is None and i['scope']=='DIAG'
            assert i['units']==(20 if key=='S4' else 1 if key=='S5' else 32768)
            print(key,i['cycles'],i['units'],i['cyc_per_unit'],i['perf_16mhz'])
            if key in ['S4','S5']:
                assert i['diff_pct']==None and i['perf_16mhz']==None
            else:
                value=Fraction(i['cycles'],i['units'])
                assert abs(i['diff_pct']-100*(value/10-1))<1e-6 and abs(i['rate_diff_pct']-100*(10/value-1))<1e-6
        bad=copy.deepcopy(record)
        bad['details']['items'][0]['cycles']+=1
        for smoke,rec in [(True,bad),(False,record)]:
            try:co.replay(task,folder,smoke,rec)
            except ValueError:pass
            else:raise ValueError('bad evidence accepted')
        tampered=copy.deepcopy(record)
        tampered['evidence']['runs/'+key+'/ram.txt']='0'*64
        assert not dp.valid(folder,tampered)
        assert task['items'][0][2]==(4000 if key=='S4' else 250 if key=='S5' else 8192000)
    # Keep the actual dispatch logic. Intercept at run_stage, before any full tool call.
    def stop(*args,**kw): raise RuntimeError('no simulation permitted here')
    dp.execute_task=stop
    dp.collector.collect=lambda *args: 'INCOMPLETE'
    for mode in ['start','recover']:
        for ok in [False,True]:
            stages=[]
            def observe(group,selected,stage,cmd,env,k):
                assert cmd==mode and group==name and selected==tasks and k==1
                stages.append(stage)
                return ok
            dp.run_stage=observe
            sys.argv=['dispatch.py','--mode',mode,'--max-workers','1']
            dp.main()
            assert stages==(['smoke','formal'] if ok else ['smoke'])
    assert not (d/'work'/name/'formal').exists()
    for tag,mode in [('01_START','start'),('03_RECOVER','recover'),('02_SMOKE','smoke'),('04_COLLECT','collect'),('05_STATUS','status')]:
        for ext in ['cmd','sh']:
            assert '--mode '+mode in (d/(tag+'.'+ext)).read_text()
        subprocess.run(['D:/git/Git/bin/bash.exe','-n',tag+'.sh'],cwd=d,check=True)
    print(name,'Bash syntax PASS, recalculated all diagnostic rates and cycle errors')
    print(name,'input, replay, reject tampering, formal gate, recovery and scale PASS')

if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--single':
        single(Path(sys.argv[2]).resolve().parent.parent,Path(sys.argv[2]).name)
        sys.exit(0)
    for s in sys.argv[1:]:
        base=Path(s).resolve()
        if base.name in ['R11S']:
            dst=base.parent/(base.name+'_verify.log')
            with dst.open('wb') as log:
                rc=subprocess.call([sys.executable,'-B',__file__,'--single',str(base)],stdout=log,stderr=subprocess.STDOUT)
            print(dst.read_text(encoding='utf8',errors='replace')[-680:])
            assert rc==0
        else:
            for file in base.glob('R11*_*.zip'):
                key=file.name[:4]
                dst=base/'qa'/(key+'_verify.log')
                with dst.open('wb') as log:
                    rc=subprocess.call([sys.executable,'-B',__file__,'--single',str(base/'qa'/key)],stdout=log,stderr=subprocess.STDOUT)
                print(dst.read_text(encoding='utf8',errors='replace')[-680:])
                assert rc==0
