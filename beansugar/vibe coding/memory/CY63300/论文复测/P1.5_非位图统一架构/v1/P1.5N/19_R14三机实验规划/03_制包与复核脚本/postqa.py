from build import *
import subprocess
which=sys.argv[1]
root=Path('D:/sim/R14check')/which
for group in sys.argv[2:]:
    name='R14'+group
    d=root/name
    env=dict(os.environ,R6_BATCH='1',PYTHONUTF8='1',TMP=str(root),TEMP=str(root))
    def run(*cmd,ok=True):
        r=subprocess.run(cmd,cwd=d,env=env,capture_output=True)
        txt=(r.stdout+r.stderr).decode('utf8','replace')
        with (root/(name+'_post.log')).open('a',encoding='utf8') as f:print(cmd,r.returncode,txt,file=f)
        if (r.returncode==0)!=ok:raise RuntimeError(txt[-560:])
        return txt
    z,=list((d/'RETURN').glob('*SMOKE_ONLY*.zip'))
    py=sys.executable
    msg=run(py,'-B','review.py',str(z),'--smoke')
    print(msg[-78:])
    run(py,'-B','review.py',str(z),ok=False)
    run('cmd.exe','/d','/c','05_STATUS.cmd')
    def unpack(path,filename):
        with zipfile.ZipFile(path) as f:return f.read(path.stem+'/'+filename)
    for step in ['02_SMOKE.cmd','04_COLLECT.cmd']:
        msg=run('cmd.exe','/d','/c',step)
        if step.startswith('02'):assert msg.count('validated, skipping')==len(json.loads(read(d/'config/tasks.json')))
        newer=Path(msg.split('SEND THIS ZIP: ')[-1].splitlines()[0])
        assert unpack(z,'metrics.csv')==unpack(newer,'metrics.csv')
        run(py,'-B','review.py',str(newer),'--smoke')
    print(name,'rerun skip, collect, verify OK')
    for f in ['metrics.csv','comparison.csv','summary.json']:
        (root/(name+'_'+f)).write_bytes(unpack(z,f))
    # Corrupt an isolated copy, without touching the ZIP or recorded evidence.
    dest=root/'qa2'/name
    with zipfile.ZipFile(z) as archive:
        ret=next(n for n in archive.namelist() if n.endswith('/ram.txt'))
        for n in archive.namelist():
            rel=n.split('/',1)[1]
            if not rel.startswith('work/smoke/'):continue
            path=dest/rel
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(archive.read(n))
        (dest/ret.split('/',1)[1]).write_bytes(b'00000000\n')
    d=dest
    assert 'modified evidence' in run('cmd.exe','/d','/c','05_STATUS.cmd')
    print('tampered output rejected')
