from pathlib import Path
from hashlib import sha256
from copy import deepcopy
import json,os,re,shutil,sys,zipfile
from rebuild import compile_one
from reference_math import checkpoints

here=Path(__file__).resolve().parent
root=here.parent
base=root/'R6split/v1/R6A'
bank=root/'R6split/v1/R6'
gsm=Path('D:/sim/R6D')
mathsrc=root/'R5split/stage/R5A'
dest=Path(sys.argv[1]).resolve()
os.environ['RISCV_PREFIX']='D:/project/tools/xpack-riscv-none-embed-gcc-8.3.0-2.3/bin/riscv-none-embed-'
seed=0x43B91D27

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

def bitcount(d,k,diag):
    sub=k+('_diag' if diag else '')
    p=bank/'engine/table08/sources'/sub
    for file in ['link.ld','park.S','main.S']:
        write(d/file,read(p/file).replace('0x12345678',hex(seed)))
    t=task(bank,k)
    t['seed']=seed
    if diag:t.update(t['diagnostic'])
    x=seed
    values=[]
    for _ in range(8192):
        x=(1664525*x+1013904223)&0xffffffff
        values.append(x)
    values[:16]=[0,0xffffffff,1,0x80000000,0x10000,0x55555555,0xaaaaaaaa,0x33333333,
                 0xcccccccc,0xf0f0f0f,0xf0f0f0f0,0xff00ff,0x1010101,0x11111111,0x7fffffff,0xdeadbeef]
    total=sum(v.bit_count() for v in values)*(1 if diag else 1200)
    t['check'].update(M5=total,E0=total,E4=total)
    return t,'-march=rv32im -mabi=ilp32 -nostdlib -nostartfiles -Wl,-T,link.ld main.S park.S'.split()

def basic(d,k,diag):
    p=mathsrc/'engine/table08/sources/FW09'
    for f in ['start.S','common.h']:
        write(d/f,read(p/f))
    ld=read(p/'board.ld').replace(' .end 0x3f0 : { *(.end) }','')
    ld=ld.replace('_data_lma = .;', '_data_lma = .;\n .end 0xff0 : { *(.end) }\n ASSERT(_data_lma + SIZEOF(.data) <= 0xff0, "ROM overlap")')
    write(d/'board.ld',ld)
    kernel=read(p/'10.c').split('int main')[0]
    if k=='M2':
        old='int32_t step = (int32_t)((f * 256) / df);'
        assert old in kernel
        kernel=kernel.replace(old,'''/* Nearest Q8 correction; exact halves round away from zero.
         * Here x starts at 4 or 5 and remains in [3,5]; df is positive. */
        int32_t half = df / 2;
        int32_t step = (f * 256 + (f < 0 ? -half : half)) / df;''')
    angle='deg*1144u' if k=='M0' else '(deg*9370165u + 4096u) >> 13'
    main=read(here/'math_main.c').replace('ANGLE_EXPRESSION',angle)
    write(d/'main.c',kernel+main)
    groups,rounds=(1000,1) if diag else (10000,20)
    ref=checkpoints(k,groups,rounds)
    t=dict(id=k,ref='math',mode='bench',park=4084,pop=False,
           check=dict(M0=0x5442380A,M2=ref[-1],M4=rounds,M5=1,M6=groups),
           items=[[10,'M3',rounds*groups*10,120.0,'0.133M次/s']])
    flags='-march=rv32im -mabi=ilp32 -O2 -mcmodel=medany -fno-section-anchors -fno-pic -ffreestanding -fno-builtin -msmall-data-limit=0 -nostdlib -Wl,--no-relax -Tboard.ld -DBOARD_MAGIC=0x5442380a start.S main.c -lgcc'.split()
    flags.extend([f'-DGROUPS={groups}',f'-DROUNDS={rounds}'])
    save(d/'reference.json',ref)
    return t,flags

def codec(d,k,diag):
    src=gsm/'engine/table08/sources/G0'
    shutil.copytree(src,d,ignore=shutil.ignore_patterns('*.bin','*.dis','*.elf','commands.txt'))
    g2=gsm/'engine/table08/sources/G2'
    optimized=['long_term','short_term']
    if k=='G6':
        optimized.append('lpc')
    for f in optimized:
        name=f+'.word.S'
        assert read(g2/name)!=read(src/name)
        shutil.copyfile(g2/name,d/name)
    write(d/'selection.txt','G2 assembly: '+', '.join(optimized)+'\nAll other files: G0.\n')
    t=task(gsm,'G0')
    if diag:t.update(t['diagnostic'])
    t['id']=k
    command=next(x for x in read(src/'commands.txt').splitlines() if x.endswith(' -o '+('G0_diag.elf' if diag else 'G0.elf')))
    return t,command.split()[1:-2]

def wrappers(pkg,d,ids,cap):
    c=d/'engine/common'
    shutil.copytree(base/'engine/common',c,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    if pkg=='R7A':
        shutil.copy(here/'math_audit.py',c/'audit.py')
        shutil.copy(here/'reference_math.py',c)
    if pkg=='R7B':
        shutil.copytree(gsm/'engine/table08/reference',d/'engine/table08/reference')
        s=read(gsm/'engine/common/audit.py')
        s=s.replace("    v=r['details']['vals']","    replay=(folder/'per_call.csv').is_file()\n    v=r['details']['vals']")
        s=s.replace("it.update(scope=","it.update(diff_pct=round(float(d*100),6),scope=")
        write(c/'audit.py',s)
    if pkg=='R7C':
        s=read(c/'audit.py').replace('both_in5=cok and ok','both_in5=None if diag else cok and ok')
        write(c/'audit.py',s)
    for f in [c/'reference.py']:
        if pkg!='R7C': f.unlink()
    s=read(c/'collector.py').replace("{1:'CRC32',7:'Bitcount',13:'ADPCM编码',14:'ADPCM解码'}",
        "{7:'Bitcount',10:'basicmath',15:'GSM编码',16:'GSM解码'}")
    s=s.replace("    audit.bench(r,t,txt,d,diag)", "    if t.get('ref')=='FW12' and not (d/'per_call.csv').is_file(): raise ValueError('missing trace')\n    audit.bench(r,t,txt,d,diag)")
    s=s.replace("    archive={'inputs.txt'", "    archive={'build.json':(ROOT/'build.json').read_bytes(),'inputs.txt'")
    s=s.replace("原版","对照").replace("候选","实验")
    if len(ids)>2:
        start=s.index('            a,b=tasks')
        end=s.index('    if issue or',start)
        rest=s[start:end].splitlines()[1:]
        s=s[:start]+'            for a,b in zip(tasks,tasks[1:]):\n'+''.join('    '+line+'\n' for line in rest)+s[end:]
        s=s.replace('len(stats)==2','len(stats)==len(tasks)').replace("len(by_stage.get('smoke',{}))==2","len(by_stage.get('smoke',{}))==len(tasks)")
    write(c/'collector.py',s)
    write(c/'dispatch.py',read(c/'dispatch.py').replace('R6. A group','R7. A group').replace('k=min(2,','k=min('+str(cap)+','))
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
        if len(ids)==3:
            s=s.replace('两组','三组').replace('两个诊断','三个诊断').replace('两个正式','三个正式').replace('与 M1 含','、M1 与 M2 含')
            s=s.replace('重复第 4、5 步。','重复第 4、5 步。第三组用 python -B manual.py M2 full，操作相同。').replace('两个目录','三个目录')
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

for p in (base,bank,mathsrc,gsm):
    check_src(p)
for spec in [('R7A',['M0','M1','M2'],basic,'Basicmath',mathsrc,2),
             ('R7B',['G5','G6'],codec,'GSM',gsm,2),
             ('R7C',['BP','BF'],bitcount,'Bitcount',bank,2)]:
    if len(sys.argv)==2 or spec[0] in sys.argv[2:]:
        build(*spec)
