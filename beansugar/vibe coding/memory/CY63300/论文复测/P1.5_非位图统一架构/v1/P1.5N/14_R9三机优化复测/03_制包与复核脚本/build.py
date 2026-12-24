from pathlib import Path
from hashlib import sha256
from copy import deepcopy
import json,os,re,shutil,sys,zipfile
from rebuild import compile_one
from make import create

here=Path(__file__).resolve().parent
root=here.parent
base=root/'R6split/v1/R6A'
mathsrc=root/'R5split/stage/R5A'
dest=Path(sys.argv[1]).resolve()
os.environ['RISCV_PREFIX']='D:/project/tools/xpack-riscv-none-embed-gcc-8.3.0-2.3/bin/riscv-none-embed-'

def sha(f):
    return sha256(f.read_bytes()).hexdigest()
def read(p):
    return p.read_text(encoding='utf8')
def write(p,s):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_bytes(s.encode())
def save(p,obj):
    write(p,json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
def task(p,key):
    return deepcopy(next(x for x in json.loads(read(p/'config/tasks.json'))['tasks'] if x['id']==key))
def check_src(p):
    for line in read(p/'SHA256SUMS.txt').splitlines():
        h,name=line.split('  ',1)
        assert h==sha(p/name),name

def wrappers(pkg,d,ids,cap):
    c=d/'engine/common'
    shutil.copytree(base/'engine/common',c,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    shutil.copyfile(here/'audit.py',c/'audit.py')
    (c/'reference.py').unlink()
    s=read(c/'collector.py').replace("{1:'CRC32',7:'Bitcount',13:'ADPCM编码',14:'ADPCM解码'}",
        "{9:'qsort',17:'Dijkstra',18:'Patricia'}")
    s=s.replace("    audit.bench(r,t,txt,d,diag)", "    if t.get('ref')=='FW12' and not (d/'per_call.csv').is_file(): raise ValueError('missing trace')\n    audit.bench(r,t,txt,d,diag)")
    s=s.replace("    archive={'inputs.txt'", "    archive={'build.json':(ROOT/'build.json').read_bytes(),'inputs.txt'")
    s=s.replace("原版","对照").replace("候选","实验")
    if len(ids)>2:
        start=s.index('            a,b=tasks')
        end=s.index('    if issue or',start)
        rest=s[start:end].splitlines()[1:]
        s=s[:start]+'            for a,b in zip(tasks,tasks[1:]):\n'+''.join('    '+line+'\n' for line in rest)+s[end:]
        s=s.replace('len(stats)==2','len(stats)==len(tasks)').replace("len(by_stage.get('smoke',{}))==2","len(by_stage.get('smoke',{}))==len(tasks)")
    s=s.replace("if left['item']!=", "if left['units']!=right['units']:continue\n                    if left['item']!=")
    if pkg=='R9C':
        s=s.replace('for a,b in zip(tasks,tasks[1:]):','for a,b in [(tasks[i],tasks[j]) for i,j in [(0,1),(1,2),(2,3),(1,4)]]:')
        s=s.replace('对照=a[', "比较范围=('纯查询单列' if b['id']=='P3' else '含建树'),对照=a[")
        s=s.replace("else '达标' if right","else '纯查询对照' if b['id']=='P3' else '达标' if right")
        assert '纯查询对照' in s and '(1,4)' in s
    write(c/'collector.py',s)
    write(c/'dispatch.py',read(c/'dispatch.py').replace('R6. A group','R9. A group').replace('k=min(2,','k=min('+str(cap)+','))
    shutil.copyfile(base/'manual.py',d/'manual.py')
    shutil.copyfile(here/'rebuild.py',d/'rebuild.py')
    for f in base.glob('0[1-5]_*'):
        s=read(f)
        if f.suffix=='.cmd':
            s=s.replace('setlocal\n','setlocal\nif not exist "%~dp0work\\temp" mkdir "%~dp0work\\temp"\nset "TEMP=%~dp0work\\temp"\nset "TMP=%TEMP%"\nset "TMPDIR=%TEMP%"\n').replace('\n','\r\n')
            s=s.replace('setlocal\r\n','setlocal\r\nset "PYTHONUTF8=1"\r\n')
        else:
            s=s.replace('exec "$PY"', 'mkdir -p "$SCRIPT_DIR/work/temp"\nexport TMPDIR="$SCRIPT_DIR/work/temp" PYTHONUTF8=1\nexec "$PY"')
        write(d/f.name,s)
    for filename in ['00_先读我.md','零基础手动Vivado仿真.md']:
        s=read(here/filename).replace('PACKAGE',pkg).replace('CTRL',ids[0]).replace('CAND',ids[1])
        if len(ids)>2:
            n={3:'三',4:'四',5:'五'}[len(ids)]
            s=s.replace('两组',n+'组').replace('两个诊断',n+'个诊断').replace('两个正式',n+'个正式').replace('与 '+ids[1]+' 含','、'+'、'.join(ids[1:])+' 含')
            s=s.replace('重复第 4、5 步。','重复第 4、5 步。其余版本依次用 '+' 和 '.join('python -B manual.py '+tid+' full' for tid in ids[2:])+'，操作相同。').replace('两个目录',n+'个目录')
        write(d/filename,s.replace('EXPERIMENT',read(here/(pkg+'.md'))).replace('WORKERS',str(cap)))
    for f in d.rglob('*.py'):
        compile(read(f),f.name,'exec')

def build(pkg,ids,creator,name,source,cap):
    d=dest/'src'/pkg
    b=d/'engine/table08'
    images=b/'images'
    images.mkdir(parents=True)
    shutil.copytree(base/'engine/rtl',d/'engine/rtl')
    shutil.copy(base/'engine/table08/tb_bench.v',b)
    tasks=[]
    specs=[]
    for key in ids:
        for diag in [False,True]:
            tag=key+('_diag' if diag else '')
            folder=b/'sources'/tag
            t,flags=creator(folder,key,diag)
            spec=dict(dir=tag,name=tag,flags=flags,park=t['park'])
            specs.append(spec)
            binary,hextext=compile_one(folder,spec,folder)
            (images/(tag+'.bin')).write_bytes(binary)
            (images/(tag+'.hex')).write_bytes(hextext)
            t.update(queue=pkg,group=pkg,img=tag,table='VIII',smoke=True)
            if not diag:
                tasks.append(t)
            else:
                tasks[-1]['diagnostic']={f:t[f] for f in ['img','items','check']}
            print(tag,len(binary),t['items'])
    save(d/'config/tasks.json',dict(total_tasks=len(tasks),tasks=tasks))
    save(d/'config/server.json',dict(package_version=pkg,groups={pkg:name},max_workers=cap,
        min_free_gb=2.0,task_timeout_sec=None,source_sha256=sha(source/'SHA256SUMS.txt')))
    save(d/'build.json',specs)
    wrappers(pkg,d,ids,cap)
    write(d/'SHA256SUMS.txt',''.join(sha(f)+'  '+f.relative_to(d).as_posix()+'\n'
          for f in sorted(d.rglob('*')) if f.is_file()))
    archive=dest/(pkg+'_'+name+'.zip')
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(d.rglob('*')):
            if f.is_file():z.write(f,f.relative_to(d.parent))
    print(archive,sha(archive))

check_src(base)
check_src(mathsrc)
for pkg,ids,name in [('R9A',['Q0','Q1','Q2'],'Qsort'),('R9B',['D0','D1','D2','D3'],'Dijkstra'),('R9C',['P0','P1','P2','P3','P4'],'Patricia')]:
    if len(sys.argv)==2 or pkg in sys.argv[2:]:
        build(pkg,ids,create,name,mathsrc,2)
