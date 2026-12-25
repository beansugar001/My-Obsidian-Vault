from build import *
import subprocess
tag=sys.argv[1]
qa=Path('D:/sim/R14check')/tag
qa.mkdir(parents=True,exist_ok=False)
for p in sorted((here/tag).glob('*.zip')):
    name=p.name.split('_')[0]
    with zipfile.ZipFile(p) as z:
        assert z.testzip() is None
        assert len(set(z.namelist()))==len(z.namelist())
        z.extractall(qa)
    folder=qa/name
    for line in read(folder/'SHA256SUMS.txt').splitlines():
        h,k=line.split('  ',1)
        assert digest(folder/k)==h
env=dict(os.environ,R6_BATCH='1',CY63300_MAX_WORKERS='2',PYTHONUTF8='1')
for g in sys.argv[2:]:
    folder=qa/('R14'+g)
    logfile=qa/(g+'.log')
    with logfile.open('wb') as stream:
        rc=subprocess.call(['cmd.exe','/d','/c','02_SMOKE.cmd'],cwd=folder,env=env,stdout=stream,stderr=subprocess.STDOUT)
    print(g,rc,read(logfile)[-480:],flush=True)
