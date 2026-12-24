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

def basic(d,k,diag):
    p=mathsrc/'engine/table08/sources/FW09'
    for f in ['start.S','common.h']:
        write(d/f,read(p/f))
    ld=read(p/'board.ld').replace(' .end 0x3f0 : { *(.end) }','')
    ld=ld.replace('_data_lma = .;', '_data_lma = .;\n .end 0xff0 : { *(.end) }\n ASSERT(_data_lma + SIZEOF(.data) <= 0xff0, "ROM overlap")')
    write(d/'board.ld',ld)
    kernel=read(p/'10.c').split('int main')[0]
    if k in ('M2','M3'):
        old='int32_t step = (int32_t)((f * 256) / df);'
        assert old in kernel
        kernel=kernel.replace(old,'''/* Nearest Q8 correction; exact halves round away from zero.
         * Here x starts at 4 or 5 and remains in [3,5]; df is positive. */
        int32_t half = df / 2;
        int32_t step = (f * 256 + (f < 0 ? -half : half)) / df;''')
    angle='deg*1144u' if k=='M0' else '(deg*9370165u + 4096u) >> 13'
    if k=='M3':
        lut=[(a*9370165+4096)>>13 for a in range(360)]
        kernel+='\nstatic const uint32_t rad_q16[360]={\n'+',\n'.join(','.join(map(str,lut[i:i+10])) for i in range(0,360,10))+'\n};\n'
        angle='rad_q16[deg]'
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
    if k.startswith('G'):
        optimized.append('lpc')
    for f in optimized:
        name=f+'.word.S'
        assert read(g2/name)!=read(src/name)
        shutil.copyfile(g2/name,d/name)
    from gsm_asm import module_text
    lib=d/'libgsm_port/src'
    changed=[]
    if k in ('G7','G8'):
        short=lib/'short_term.c'
        body=read(short)
        start=body.index('tmp2 =  ( tmp1 == MIN_WORD')
        stop=body.index('v[i+1] = GSM_ADD( v[i], tmp1);',start)+len('v[i+1] = GSM_ADD( v[i], tmp1);')
        body=body[:start]+'''/* R8: the fixed-point library entry points documented in add.c. */
            sri = gsm_sub(sri, gsm_mult_r(tmp1, tmp2));
            v[i+1] = gsm_add(tmp2, gsm_mult_r(tmp1, sri));'''+body[stop:]
        write(short,body)
        changed.append('short_term')
    if k=='G8':
        for module in ['decode','long_term']:
            f=lib/(module+'.c')
            body=read(f)
            i=body.index('void Gsm_Long_Term_Synthesis_Filtering') if module=='long_term' else 0
            body=body[:i]+body[i:].replace('GSM_MULT_R(', 'gsm_mult_r(').replace('GSM_ADD(', 'gsm_add(')
            write(f,body)
            changed.append(module)
    for mod in changed:
        write(d/(mod+'.word.S'),module_text(d,mod))
    write(d/'selection.txt','Parent G6: G2 encoder reads in long_term, short_term and lpc. Other modules from G0.\nRecompiled portable arithmetic: '+str(changed)+'\n')
    t=task(gsm,'G0')
    if diag:t.update(t['diagnostic'])
    t['id']=k
    command=next(x for x in read(src/'commands.txt').splitlines() if x.endswith(' -o '+('G0_diag.elf' if diag else 'G0.elf')))
    return t,command.split()[1:-2]

def wrappers(pkg,d,ids,cap):
    c=d/'engine/common'
    shutil.copytree(base/'engine/common',c,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    if pkg=='R8A':
        shutil.copy(here/'math_audit.py',c/'audit.py')
        shutil.copy(here/'reference_math.py',c)
    if pkg=='R8B':
        shutil.copy(here/'gsm_asm.py',d)
        shutil.copytree(gsm/'engine/table08/reference',d/'engine/table08/reference')
        s=read(gsm/'engine/common/audit.py')
        s=s.replace("    v=r['details']['vals']","    replay=(folder/'per_call.csv').is_file()\n    v=r['details']['vals']")
        s=s.replace("it.update(scope=","it.update(diff_pct=round(float(d*100),6),scope=")
        write(c/'audit.py',s)
    if pkg=='R8C':
        shutil.copyfile(here/'search_audit.py',c/'audit.py')
    for f in [c/'reference.py']:
        f.unlink()
    s=read(c/'collector.py').replace("{1:'CRC32',7:'Bitcount',13:'ADPCM编码',14:'ADPCM解码'}",
        "{8:'Stringsearch',10:'basicmath',15:'GSM编码',16:'GSM解码'}")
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
    write(c/'dispatch.py',read(c/'dispatch.py').replace('R6. A group','R8. A group').replace('k=min(2,','k=min('+str(cap)+','))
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
            n={3:'三',4:'四'}[len(ids)]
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
            if pkg=='R8B':
                spec['modules']={'G6':[],'G7':['short_term'],'G8':['short_term','long_term','decode']}[key]
            specs.append(spec)
            binary,hextext=compile_one(folder,spec,folder)
            if key=='G6':
                assert binary==(Path('D:/CY_SIM/R7_QA/v2/src/R7B/engine/table08/images')/(tag+'.bin')).read_bytes()
            if key in ['M0','M1','M2']:
                assert binary==(Path('D:/CY_SIM/R7_QA/v4/src/R7A/engine/table08/images')/(tag+'.bin')).read_bytes()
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

def search(d,k,diag):
    from string_work import make_search
    return make_search(d,k,diag,mathsrc)

for p in (base,mathsrc,gsm):
    check_src(p)
for spec in [('R8A',['M0','M1','M2','M3'],basic,'Basicmath',mathsrc,2),
             ('R8B',['G6','G7','G8'],codec,'GSM',gsm,2),
             ('R8C',['S0','S1','S2','S3'],search,'Stringsearch',mathsrc,2)]:
    if len(sys.argv)==2 or spec[0] in sys.argv[2:]:
        build(*spec)
