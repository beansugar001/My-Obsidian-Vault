import os,sys,subprocess as sp,struct,hashlib,json,zipfile,shutil,re,copy
from pathlib import Path
root=Path(__file__).resolve().parent
src=root.parent/"R5split/stage/R5A"
n8=Path(sys.argv[1])
out=root/sys.argv[2]/"R6"
out.mkdir(parents=True)
def read(p):return p.read_text(encoding="utf8")
def put(p,s):
    p.parent.mkdir(exist_ok=True,parents=True)
    p.write_bytes(s.encode())
def save(p,d):put(p,json.dumps(d,ensure_ascii=False,indent=2)+"\n")
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for line in read(src/'SHA256SUMS.txt').splitlines():
    h,n=line.split("  ",1)
    assert sha(src/n)==h,n
for f in src.glob("0[1-5]_*"):
    put(out/f.name,read(f).replace("R5_BATCH","R6_BATCH"))
e=out/'engine'
for d in ['common','rtl','table07']:shutil.copytree(src/'engine'/d,e/d)
b=e/'table08'
im=b/'images'
im.mkdir(parents=True)
shutil.copy(src/'engine/table08/tb_bench.v',b)
c=e/'common'
cfg=json.loads(read(src/'config/server.json'))
cfg.update(package_version='P15N_R6',max_workers=2,groups={})
orig=json.loads(read(src/'config/tasks.json'))['tasks']
tasks=[]
compiler="D:/project/tools/xpack-riscv-none-embed-gcc-8.3.0-2.3/bin/riscv-none-embed-"
def assemble(name,s,ld,park):
    folder=b/'sources'/name
    put(folder/'main.S',s)
    put(folder/'link.ld',ld)
    files=["main.S"]
    if park:
        shutil.copy(src/'engine/table08/sources/FW01/park.S',folder)
        files.append("park.S")
    def run(tool,*args):
        return sp.check_output([compiler+tool+".exe",*args],cwd=folder,env=dict(os.environ,TMP=str(folder),TEMP=str(folder),TMPDIR=str(folder)))
    flags=['-Wl,--no-relax'] if name.startswith('A0') else []
    run('gcc','-march=rv32im','-mabi=ilp32','-nostdlib','-nostartfiles',*flags,'-Wl,-T,link.ld','-o',f'{name}.elf',*files)
    run('objcopy','-O','binary',f'{name}.elf',str(im/(name+'.bin')))
    put(folder/'program.dis',run('objdump','-d',f'{name}.elf').decode())
    data=(im/(name+'.bin')).read_bytes()
    put(im/(name+'.hex'),''.join('%08x\n'%i for i, in struct.iter_unpack('<I',data)))
    return data
for code,title,fw in [('C2','CRC32 四字展开','FW01'),('BP','Bitcount 硬件计数后累加','FW06'),('BF','Bitcount 硬件融合计数累加','FW06'),('B2','Bitcount 原版双字','FW06'),('B4','Bitcount 软件四字','FW06'),('A1','ADPCM 优化编码及原解码','FW11'),('C0','CRC32 原版','FW01'),('A0','ADPCM 原版','FW11')]:
    t=copy.deepcopy(next(i for i in orig if i['img']==fw))
    t.update(id=code,img=code,group=code,smoke=True,pop=code in ('BP','BF'),ref=fw)
    cfg['groups'][code]=title
    ref=src/'engine/table08/sources'/fw
    f=next(x for x in ref.glob("*.S") if x.name!='park.S')
    expected=src/'engine/table08/images'/(fw+'.bin')
    if code in ('A1','C2'):
        tag={'A1':'adp_A1_full80','C2':'crc_C2_full250'}[code]
        f=n8/'02_源码与构建'/tag/(tag+'.S')
        expected=f.with_suffix('.bin')
        t['park']={'A1':0xff4,'C2':0x7f4}[code]
    s=read(f)
    diag=copy.deepcopy(t['check'])
    if fw=='FW06':
        ld=read(ref/'link.ld')
        x=s.index('swar_loop:\n')+len('swar_loop:\n')
        y=s.index('    addi s10, s10, 8',x)
        body=s[x:y]
        if code=='B4':
            s=s[:y]+body.replace('0(s10)','8(s10)').replace('4(s10)','12(s10)')+s[y:].replace('s10, s10, 8','s10, s10, 16',1)
        if t['pop']:
            op="    .insn r 0x2b, 0, 0, t0, a0, zero\n    add a6, a6, t0\n" if code=='BP' else "    .insn r 0x2b, 0, 0, a6, a0, a6\n"
            s=s[:x]+"    lw a0, 0(s10)\n"+op+s[y:].replace('s10, s10, 8','s10, s10, 4',1)
        if code!='B2':s=s.replace('SWAR_MUL (register-only parallel popcount, 2x unrolled)',title)
        ds=s.replace('li s8, 1200','li s8, 1')
        diag.update(M3=1,M4=1,E9=1,M5=130920,E0=130920,E4=130920)
    elif fw=='FW01':
        ld=read(ref/'revc.ld').replace('000003f0','000007f0') if code=='C2' else read(ref/'revc.ld')
        ds=s.replace('li s5, 250','li s5, 2')
        diag.update(M3=2,M4=2,E4=2,E9=2,E14=2,M5=0x185c187e,E0=0x185c187e,E5=0x185c187e,E10=0x185c187e)
    else:
        ld="ENTRY(_start)\nSECTIONS {\n  . = 0x00000000;\n  .text : { *(.text) }\n  .rodata.tbl : { *(.rodata.tbl) }\n  . = 0x%08x;\n  .text.park : { *(.text.park) }\n}\n"%(t['park']-4)
        ds,num=re.subn(r'(li\s+(?:t1|s11),\s*)80\b',r'\g<1>2',s)
        assert num==3 and 'li    t1, 8000' in ds
        diag.update(M3=2,M4=2,E0=2,E6=2)
    items=copy.deepcopy(t['items'])
    for it in items:it[2]=diag['M2']*diag['M3']
    t['diagnostic']=dict(img=code+'_diag',check=diag,items=items)
    tasks.append(t)
    for name,asm in ((code,s),(code+'_diag',ds)):
        raw=assemble(name,asm,ld,fw!='FW11')
        assert raw[t['park']:t['park']+4]==b'\x6f\0\0\0'
        if code not in ('BF','BP','B4') and name==code:
            assert raw==expected.read_bytes(),(name,len(raw),len(expected.read_bytes()))
    if code=='BF':
        alt=ds.replace('li t1, 0x12345678','li t1, 0x6d2b79f5')
        assert alt!=ds
        assemble('BF_alt',alt,ld,True)
    print(code, len(raw),sha(im/(code+'.bin')))
for i in orig:
    if i['mode']!='irq':continue
    i['paper_max']=29 if i['base'] else 35
    tasks.append(i)
    cfg['groups'][i['group']]='IRQ '+('BASE' if i['base'] else 'SEHTAG')
    path=e/'table07/prebuilt'/i['img']
    meta=json.loads(read(path.with_suffix('.json')))
    meta['ISR_READ']=meta['ISR_BODY']
    meta['ISR_BODY']=re.search(r'(?m)^([0-9a-f]+) <timer_isr_c>:',read(path.with_suffix('.dis')))[1]
    save(path.with_suffix('.json'),meta)
save(out/'config/server.json',cfg)
save(out/'config/tasks.json',dict(total_tasks=len(tasks),tasks=tasks))
save(out/'manifests/skipped_items.json',[])
exec(compile(read(root/'patch.py'),'patch.py','exec'))
for f in (root/'docs').glob('*'):shutil.copy(f,out)
for f in c.glob('*.py'):compile(read(f),f.name,'exec')
put(out/'SHA256SUMS.txt',''.join(sha(f)+'  '+f.relative_to(out).as_posix()+'\n' for f in sorted(out.rglob('*')) if f.is_file()))
with zipfile.ZipFile(out.parent/'R6.zip','w',zipfile.ZIP_DEFLATED) as z:
    for f in sorted(out.rglob('*')):
        if f.is_file():z.write(f,f.relative_to(out.parent))
print(sha(out.parent/'R6.zip'))
