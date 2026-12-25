from build import *
import subprocess, tempfile
target=Path('D:/sim/R14check')/sys.argv[1]
test=target/'qa2'
test.mkdir(exist_ok=False)
env=dict(os.environ,R6_BATCH='1',PYTHONUTF8='1',TMP=str(test),TEMP=str(test))
for zpath in sorted((here/sys.argv[1]).glob('*.zip')):
    name=zpath.name[:4]
    with zipfile.ZipFile(zpath) as z:z.extractall(test)
    d=test/name
    def run(*cmd,success=True):
        result=subprocess.run(cmd,env=env,cwd=d,capture_output=True)
        out=(result.stdout+result.stderr).decode('utf8',errors='replace')
        with (test/(name+'.log')).open('a',encoding='utf8') as f:print(cmd,result.returncode,out,file=f)
        if (result.returncode==0)!=success:raise RuntimeError(str(cmd)+' '+out[-290:])
        return out
    py=sys.executable
    for sh in d.glob('*.sh'):
        run('D:/git/Git/bin/bash.exe','-n',sh.name)
    print(name,'rebuild',flush=True)
    run(py,'-B','rebuild.py')
    tasklist=json.loads(read(d/'config/tasks.json'))
    for task in tasklist:
        if 'formal' not in task:continue
        run(py,'-B','engine/common/dispatch.py','--mode','prepare','--task',task['id'])
        folder=d/'work/manual/formal'/task['id']
        img=task['formal']['img']
        assert (folder/(img+'.hex')).read_bytes()==(d/'engine/table08/images'/(img+'.hex')).read_bytes()
        assert '-runall' in read(folder/'go.f') and '_diag' not in read(folder/'go.f')
        assert 'BASE_MODE' in read(folder/'x.f')
    print(name,'manual formal configs OK',flush=True)
    for file in ['05_STATUS.cmd','04_COLLECT.cmd']:run('cmd','/d','/c',file)
    old=next((d/'RETURN').glob('*INCOMPLETE*.zip'))
    run(py,'-B','review.py',str(old),success=False)
    rom=d/'engine/table08/images'/(tasklist[0]['formal']['img']+'.hex')
    data=rom.read_bytes()
    rom.write_bytes(data+b'00\n')
    msg=run('cmd','/d','/c','01_START.cmd',success=False)
    assert 'hash failed' in msg and list((d/'RETURN').glob('*FAILED*zip'))
    rom.write_bytes(data)
    print(name,'incomplete, tamper and fail collect OK',flush=True)
    # No RTL results are generated here. Only non-launch checks.
    run(py,'-B','-c',"import sys;sys.path.insert(0,'engine/common');import dispatch as r; ctx=r.lock();ctx.__enter__(); r.main()", '--mode','collect',success=False)
    print(name,'lock OK',flush=True)
