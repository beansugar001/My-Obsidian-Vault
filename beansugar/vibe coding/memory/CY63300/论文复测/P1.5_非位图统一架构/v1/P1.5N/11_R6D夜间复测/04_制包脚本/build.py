import sys,os,shutil,re,subprocess as sp,json,hashlib,struct,zipfile,copy
from pathlib import Path
here=Path(__file__).resolve().parent
p=Path(sys.argv[1])
base=here.parent/'R5split/stage/R5A'
s=base/'engine/table08/sources'
build=here/sys.argv[2]
out=build/'R6D'
c=out/'engine/common'
b=out/'engine/table08'
im=b/'images'
im.mkdir(parents=True)
def read(f):return f.read_text(encoding='utf8')
def put(f,text):
    f.parent.mkdir(exist_ok=True,parents=True)
    f.write_bytes(text.encode())
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def save(f,x):put(f,json.dumps(x,ensure_ascii=False,indent=2)+'\n')
for line in read(base/'SHA256SUMS.txt').splitlines():
    h,file=line.split('  ',1)
    assert sha(base/file)==h
prior=here.parent/'R6split/v1/R6C'
for line in read(prior/'SHA256SUMS.txt').splitlines():
    h,file=line.split('  ',1)
    assert sha(prior/file)==h
shutil.copytree(prior/'engine/rtl',out/'engine/rtl')
shutil.copy(prior/'engine/table08/tb_bench.v',b)
c.mkdir()
for n in ('env_check.py','runner.py','validators.py'):shutil.copy(prior/'engine/common'/n,c)
for i in ('FW10','FW12'):shutil.copytree(s/i,b/'sources'/i)
ref=b/'reference'
ref.mkdir()
shutil.copy(next(p.glob('TableVIII_第四批*/源码与构建/reference.bin')),ref/'fft.bin')
for tag in ('enc_gsm','dec_pcm','in_pcm'):
    f=next(p.glob('TableVIII_第五批*/实验工程/lib22_50f_'+tag+'.bin'))
    shutil.copy(f,ref)
pref='D:/project/tools/xpack-riscv-none-embed-gcc-8.3.0-2.3/bin/riscv-none-embed-'
rv=['-march=rv32im','-mabi=ilp32','-fwrapv','-ffreestanding','-nostdlib','-msmall-data-limit=0','-mcmodel=medany']
flags=rv+['-Os','-fno-section-anchors','-fno-strict-aliasing','-ffunction-sections','-fdata-sections','-DSASR','-DNeedFunctionPrototypes=1','-DNDEBUG','-Ilibgsm_port/inc','-I.']+['-ffixed-t'+str(i) for i in range(3,7)]
def run(d,tool,*args):
    cmd=[pref+tool+'.exe',*args]
    with (d/'commands.txt').open('a',encoding='utf8') as log:log.write(' '.join(cmd)+'\n')
    return sp.check_output(cmd,cwd=d,env=dict(os.environ,TMP=str(d),TEMP=str(d),TMPDIR=str(d)))
def compileasm(d,file,name,*defs):
    raw=run(d,'gcc',*flags,*defs,'-S',file,'-o','-').decode().replace('\r','')
    assert not re.search(r'\bt[3456]\b',raw)
    def fix(m):
        reg,x=m.groups()
        return f'lui {reg},%hi({x})\n addi {reg},{reg},%lo({x})' if x.startswith(('gsm_','e.','s.','pcm','frame')) or x=='s' else m[0]
    raw=re.sub(r'\blla\s+(\w+),([^\s]+)',fix,raw)
    def expand(m):
        op,reg,off,ptr=m.groups()
        n=24 if 'b' in op else 16
        ops=[f'addi t3,{ptr},{off or 0}','andi t4,t3,3','slli t4,t4,3','andi t3,t3,-4','lw t5,0(t3)']
        if op.startswith('s'):
            ops += [f'slli t6,{reg},{n}',f'srli t6,t6,{n}','sll t6,t6,t4','xor t6,t6,t5','srl t6,t6,t4',f'slli t6,t6,{n}',f'srli t6,t6,{n}','sll t6,t6,t4','xor t5,t5,t6','sw t5,0(t3)']
        else:
            shift='srli' if op.endswith('u') else 'srai'
            ops+=['srl t5,t5,t4',f'slli t5,t5,{n}',f'{shift} {reg},t5,{n}']
        return '\n'.join(ops)
    put(d/name,re.sub(r'^\s*(lb|lbu|lh|lhu|sb|sh)\s+(\w+),(-?\d*)\((\w+)\)\s*$',expand,raw,flags=re.M))
def gsm(d,code):
    lib=d/'libgsm_port/src'
    if code=='G1':
        file=lib/'long_term.c'
        txt=read(file)
        txt,n=re.subn(r'word\s+wt\[40\];','longword wt[40], history[120];',txt)
        assert n==1
        txt=txt.replace('for (k = 0; k <= 39; k++) wt[k] =','for (k = 0; k < 120; ++k) history[k] = dp[k - 120];\n    for (k = 0; k <= 39; k++) wt[k] =',1)
        txt=txt.replace('wt[k] * dp[k - lambda]','wt[k] * history[k + 120 - lambda]')
        assert 'history[k + 120 - lambda]' in txt
        put(file,txt)
        compileasm(d,'libgsm_port/src/long_term.c','long_term.word.S')
    pattern=r'(?m)^addi t3,(\w+),(-?\d+)\nandi t4,t3,3\nslli t4,t4,3\nandi t3,t3,-4\nlw t5,0\(t3\)\nsrl t5,t5,t4\nslli t5,t5,(16|24)\n(srli|srai) (\w+),t5,\3$'
    exclusive={'Gsm_Long_Term_Predictor','Gsm_RPE_Encoding','Short_term_analysis_filtering','Gsm_Short_Term_Analysis_Filter'}
    files=[]
    count=0
    for name in sorted(lib.glob('*.c')):
        fn=name.stem+'.word.S'
        files.append(fn)
        if code not in ('G2','G3','G4'):continue
        def native(m):
            base,off,sh,sign,rd=m.groups()
            return '\tl'+('h' if sh=='16' else 'b')+('u' if sign=='srli' else '')+f'\t{rd},{off}({base})'
        parts=re.split(r'(?m)(?=^[A-Za-z_]\w*:\n)',read(d/fn))
        for k,part in enumerate(parts):
            function=part.split(':',1)[0]
            encoder=name.stem in ('preprocess','lpc','code','gsm_encode') or function in exclusive
            if code=='G3' or (code=='G2' and encoder) or (code=='G4' and function=='Gsm_Long_Term_Predictor'):
                parts[k],n=re.subn(pattern,native,part)
                count+=n
        put(d/fn,''.join(parts))
    print(code,'native load sites',count)
    if code in ('G2','G3','G4'):assert count>0
    compileasm(d,'bench.c','diag.word.S','-DF=2','-DR=1')
    return files
def fft(d,code):
    h=d/'fft512_v3_opt.h'
    text=read(h)
    if code in ('F1','F2','F4','F5'):
        j=text.index('    /* 1.')
        k=text.index('        int32_t tr = re[a]',j)
        block="""    /* Compute the nine-bit permutation in the timed kernel. */
    uint32_t b = 0;
    for (uint32_t a=1; a<FFT512_N; ++a) {
"""
        if code in ('F1','F4'):
            block+="""        uint32_t x = ((a & 0x5555u)<<1) | ((a>>1)&0x5555u);
        x = ((x & 0x3333u)<<2) | ((x>>2)&0x3333u);
        x = ((x & 0x0f0fu)<<4) | ((x>>4)&0x0f0fu);
        b = ((x & 255u)<<1) | (x>>15);
"""
        else:
            block+="""        uint32_t mask = FFT512_N >> 1;
        while (b & mask) { b ^= mask; mask >>= 1; }
        b ^= mask;
"""
        block+='        if (a >= b) continue;\n'
        text=text[:j]+block+text[k:]
    if code in ('F3','F4','F5'):
        j=text.index('        /* j = 1..')
        k=text.index('\n    }\n\n    if (inverse)',j)
        text=text[:j]+"""        /* Block outer, twiddle inner. Keep the same Q31 product rounding. */
        for(k=0;k<FFT512_N;k+=m) {
            for(j=1;j<half;++j) {
                uint32_t lo=k+j,hi=lo+half, u=j*step;
                int32_t wr=FFT512_COS_Q31[u];
                int32_t wi=inverse ? FFT512_SIN_Q31[u] : -FFT512_SIN_Q31[u];
                int32_t vr=re[hi],vi=im[hi],ur=re[lo],ui=im[lo];
                int32_t tr=2*(mulh_s32(wr,vr)-mulh_s32(wi,vi));
                int32_t ti=2*(mulh_s32(wr,vi)-mulh_s32(-wi,vr));
                re[lo]=ur+tr; im[lo]=ui+ti;
                re[hi]=ur-tr; im[hi]=ui-ti;
            }
        }"""+text[k:]
    if code!='F0':
        text=text[:text.index('/* V3:')]+'/* R6D '+code+' */\n'+text[text.index('static inline int32_t'):]
        text=text.replace('twiddle-outer with j=0 peeled out','j=0 peeled out')
        text=text.replace(')) << 1;', ')) * 2;')
        put(h,text)
    env=dict(os.environ,TMP=str(d),TEMP=str(d),TMPDIR=str(d))
    sp.check_call(['gcc','-O2','-fwrapv','ref.c','-o','pc.exe'],cwd=d,env=env)
    assert sp.check_output([str(d/'pc.exe')],cwd=d,env=env)==(ref/'fft.bin').read_bytes()
    (d/'pc.exe').unlink()
def finish(d,name,t):
    run(d,'objcopy','-O','binary',name+'.elf',name+'.bin')
    raw=(d/(name+'.bin')).read_bytes()
    put(d/(name+'.dis'),run(d,'objdump','-d',name+'.elf').decode())
    assert raw[t['park']:t['park']+4]==b'\x6f\0\0\0'
    if name in ('F0','G0'):
        assert raw==(base/'engine/table08/images'/(t['ref']+'.bin')).read_bytes(),name
        print(name,'matches baseline')
    put(im/(name+'.hex'),''.join('%08x\n'%i for i, in struct.iter_unpack('<I',raw)))
master=json.loads(read(base/'config/tasks.json'))['tasks']
tasks=[]
for code in ['G0','G2','G1','G4','G3','F0','F1','F3','F4','F2','F5']:
    isg=code.startswith('G')
    fw='FW12' if isg else 'FW10'
    d=b/'sources'/code
    shutil.copytree(b/'sources'/fw,d)
    t=copy.deepcopy(next(x for x in master if x['img']==fw))
    t.update(ref=fw,group='R6D',id=code,img=code,smoke=True,pop=False)
    diag=copy.deepcopy(t['check'])
    if isg:
        files=gsm(d,code)
        vec=read(d/'gsm_vectors_50f.h')
        one=lambda which:int(re.findall(r'0x[\da-f]+',vec.split('GSM_EXP_'+which+'_FNV[50] = {')[1])[1],16)
        diag.update(M2=2,M3=1,M4=1,E1=one('ENC'),E2=2,E5=one('DEC'),E6=2)
    else:
        fft(d,code)
        diag.update(M3=2,M4=2,E2=2,E6=2)
    items=copy.deepcopy(t['items'])
    for it in items:it[2]=2
    t['diagnostic']=dict(img=code+'_diag',check=diag,items=items)
    for short in (False,True):
        name=code+('_diag' if short else '')
        if isg:
            run(d,'gcc',*flags,'-Wl,--gc-sections,--no-relax','-Tfull.ld','start.S','diag.word.S' if short else 'full.word.S',*files,'-lgcc','-o',name+'.elf')
        else:
            run(d,'gcc',*rv,'-O2','-Wl,--no-relax','-DN='+('2' if short else '250'),'-Tfull.ld','start.S','bench.c','-o',name+'.elf')
        finish(d,name,t)
    tasks.append(t)
save(out/'config/tasks.json',dict(tasks=tasks))
print('compiled',len(tasks))
