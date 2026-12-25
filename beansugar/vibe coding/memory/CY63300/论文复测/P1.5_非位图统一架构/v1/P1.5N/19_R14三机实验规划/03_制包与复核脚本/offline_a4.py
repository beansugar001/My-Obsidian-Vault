from build import *
import subprocess
from concurrent.futures import ThreadPoolExecutor
qa=here/'offline'
qa.mkdir(exist_ok=True)
iss=read(here.parent/'R13F/iss_rv32im.c').replace('case 0x2b: if','case 0x2b: if(!f7 && !f3){r[d]=b+__builtin_popcount(a);break;} if')
iss=iss.replace("case 0x2b:", "case 0x2b: if(f7==2){r[d]=b^ram[1024+f3*256+((a>>(8*(f3&3)))&255)];break;}")
write(qa/'iss.c',iss)
subprocess.run(['gcc','-O3','-fwrapv','iss.c','-o','iss.exe'],check=True,cwd=qa)
def check(pair):
    root,task=pair
    name=task['id']
    if 'formal' not in task or not name.startswith('A5'):return
    for mode in ['smoke','formal']:
        spec=task[mode]
        img=spec['img']
        logfile=qa/(img+'.log')
        code=root/'engine/table08/images'/(img+'.bin')
        with logfile.open('wb') as log:
            r=subprocess.run([str(qa/'iss.exe'),str(code),'0',hex(spec['park']),'0x20000000','65536',img+'.ram'],cwd=qa,stdout=log,stderr=subprocess.STDOUT)
        print(img,r.returncode,read(logfile).splitlines()[0][:95],flush=True)
        assert r.returncode==0
with ThreadPoolExecutor(3) as pool:
    list(pool.map(check,[(p,t) for p in out.glob('R14?') for t in json.loads(read(p/'config/tasks.json'))]))
