from pathlib import Path
import csv, hashlib, json, os, re, shutil, struct, sys, zipfile
from datetime import datetime

here = Path(__file__).resolve().parent
src = here / 'inputs'
sys.path.insert(0, str(src/'R11S'))
from rebuild import compile_one
os.environ['RISCV_PREFIX']='D:/project/tools/xpack-riscv-none-embed-gcc-8.3.0-2.3/bin/riscv-none-embed-'
vault=Path(r'D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\P1.5_非位图统一架构\v1\P1.5N')
out=here/'stage'
def write(p,s):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_bytes(s.encode('utf8'))
def read(p):
    return p.read_text('utf8')
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,data):
    write(p,json.dumps(data,ensure_ascii=False,indent=2)+'\n')
def basepath(k):
    return src/k/'engine/table08'
asmflags='-march=rv32im -mabi=ilp32 -nostdlib -nostartfiles -Wl,--no-relax -Tlink.ld main.S'.split()

def aes(d,task,diag):
    enc=task.endswith('E')
    version=int(task[1])
    row=list(csv.reader((vault/'03_输入核验.csv').read_text('utf-8-sig').splitlines()))[2 if enc else 3]
    original=Path(row[14])
    assert digest(original)==row[17].lower()
    for fname in (['keys.bin','sbox.bin'] if enc else ['dkeys.bin','invsbox.bin']):
        shutil.copy(original.parent/fname,d)
    name='FW02' if enc else 'FW03'
    for fname in ('link.ld','park.S'):
        shutil.copy(basepath('R4')/'sources/FW03'/fname,d)
    code=read(original)
    if enc:
        code=code[:code.index(' .rept 19')]
    rounds=1 if diag else 140
    code=code.replace('s8,140','s8, 140').replace('li s8, 140','li s8, '+str(rounds))
    if version:
        # Pair independent table accesses. The original order of rows and all loads stay intact.
        lo=code.index('    .macro' if not enc else ' .macro')
        hi=code.index('    mv a0, a4' if not enc else ' mv a0,a4',lo)
        group=re.findall(r'^\s*d?mix\s+(a\d),\s*(a\d),\s*(\d+),\s*(\d+)',code[lo:hi],re.M)
        assert len(group)==16
        scheduled=[]
        for i in range(0,16,2):
            if i==8:
                scheduled.extend([' li t0, 2048',' add t2, t2, t0'])
            pair=group[i:i+2]
            for (rs,rd,shift,offset),addr in zip(pair,['t0','t3']):
                lane=int(shift)//8
                if version==2:
                    scheduled.append(f' .insn r 0x2b, {lane}, 1, {addr}, {rs}, t2')
                else:
                    op='slli' if lane==0 else 'srli'
                    amount=2 if lane==0 else int(shift)-2
                    scheduled.extend([f' {op} {addr},{rs},{amount}',f' andi {addr},{addr},1020',f' add {addr},{addr},t2'])
            for (_,_,_,offset),addr in zip(pair,['t0','t3']):
                scheduled.append(f' lw {addr},{offset}({addr})')
            for (_,rd,_,_),addr in zip(pair,['t0','t3']):
                scheduled.append(f' xor {rd},{rd},{addr}')
        if version in (4,5):
            # The final step uses the second 4 KiB table. Both tables are filled by the original program.
            def lookup(last):
                lines=[]
                for rs,rd,shift,_ in group:
                    bank=int(shift)//8+4*last
                    lines.append(f' .insn r 0x2b, {bank}, 2, {rd}, {rs}, {rd}')
                return '\n'.join(lines)
            first=code.index('round:\n')
            end=code.index('    sw a0, 0(s10)' if not enc else ' sw a0,0(s10)',hi)
            pre=code[code.index('normal:\n',first)+8:lo]
            copy='\n'.join(f' mv a{i},a{i+4}' for i in range(4))+'\n'
            suffix=code[end:]
            if version==4:
                code=code[:first].replace('li t6,10\n','li t6,9\n').replace('li t6, 10\n','li t6, 9\n')
                code+='round:\n'+pre+lookup(0)+'\n'+copy+' addi t6,t6,-1\n bnez t6,round\n'
                code+=pre+lookup(1)+'\n'+copy+suffix
            else:
                # One loop owns key progression and state transfer for both table banks.
                code=code[:first]+'round:\n'+pre+' addi t6,t6,-1\n beqz t6,last_bank\n'
                code+=lookup(0)+'\n j commit_state\nlast_bank:\n'+lookup(1)
                code+='\ncommit_state:\n'+copy+' bnez t6,round\n'+suffix
        else:
            code=code[:lo]+'\n'.join(scheduled)+'\n'+code[hi:]
        # End-of-key pointer stays in a register for all blocks.
        if version not in (4,5):code=code.replace('begin_aes:', ' addi t4,s4,144\nbegin_aes:')
        code=re.sub(r'\s+li t0,\s*1\s+bne t6,\s*t0,\s*normal','\n bne s11,t4,normal',code)
    write(d/'main.S',code)
    if not diag and version==0:
        original_bin=(basepath('R4')/'images'/(name+'.bin')).read_bytes()
        assert hashlib.sha256(original_bin).hexdigest()==row[18].lower()
        # Original encryption image contains explicit NOP padding.
        if enc:
            write(d/'main.S',code+' .rept 19\n nop\n .endr\n')
    return asmflags+['park.S'],0x5f4,rounds

def bench_b(d,key,diag):
    pop=key.startswith('POP')
    tag=key.split('_')[1]
    origin='R6A' if pop else 'R13F'
    old=basepath(origin)/'sources'/(tag+('_diag' if diag else ''))
    for f in old.iterdir():
        if f.suffix in ['.S','.ld']:shutil.copy(f,d)
    if key.endswith('_NEW'):
        a,b=('0x12345678','0x14B01225') if pop else ('0x13572468','0x14B01225')
        code=read(d/'main.S')
        assert a in code
        write(d/'main.S',code.replace(a,b))
    return asmflags+(['park.S'] if pop else []), (0x3f4 if pop else 0x3ff4),1 if diag else (1200 if pop else 120)

def search(d,task,diag):
    var,t=task.split('_')
    v=int(var[1:])
    n=1 if diag else 250
    old=basepath('R11S')/'sources/S13'
    for f in ['start.S','common.h','board.ld']:shutil.copy(old/f,d)
    code=read(old/'main.c')
    # Same per-call timing, output packing, mask generation and memory layout.
    start=code.index('#if VARIANT==4')
    end=code.index('    /* Shift-Or:',start)
    code=code[:start]+'#if VARIANT!=3\n'+code[end:]
    code=code.replace('#if VARIANT==13','#if VARIANT>=13')
    start=code.index('#if VARIANT==10')
    end=code.index('#undef STEP',start)
    code=code[:start]+'''#if VARIANT==14
    for(unsigned i=0;i<N;i+=8){
        STEP(i);STEP(i+1);STEP(i+2);STEP(i+3);
        STEP(i+4);STEP(i+5);STEP(i+6);STEP(i+7);
    }
#elif VARIANT==15
    for(unsigned i=0;i<N;i+=4){
        uint32_t m0=masks[(unsigned char)t[i]];
        uint32_t m1=masks[(unsigned char)t[i+1]];
        uint32_t m2=masks[(unsigned char)t[i+2]];
        uint32_t m3=masks[(unsigned char)t[i+3]];
        __asm__ volatile("" : "+r"(m0),"+r"(m1),"+r"(m2),"+r"(m3));
        state=(state<<1)|m0;
        if(FULL_MATCH(state))record(&w,i+1-PAT);
        state=(state<<1)|m1;
        if(FULL_MATCH(state))record(&w,i+2-PAT);
        state=(state<<1)|m2;
        if(FULL_MATCH(state))record(&w,i+3-PAT);
        state=(state<<1)|m3;
        if(FULL_MATCH(state))record(&w,i+4-PAT);
    }
#else
    for(unsigned i=0;i<N;i+=4){STEP(i);STEP(i+1);STEP(i+2);STEP(i+3);}
#endif
'''+code[end:]
    if t!='T2':
        seed='0x13572468' if t=='T1' else '0x14c01225'
        start=code.index('    unsigned i=0;',code.index('static void init'))
        end=code.index('    for(unsigned j=0;j<PAT',start)
        code=code[:start]+'    uint32_t seed='+seed+'u;\n'+'''    for(unsigned i=0;i<N/4;i++){
        uint32_t x=0;
        for(unsigned k=0;k<4;k++){
            seed=seed*1664525u+1013904223u;
            x|=(32u+((seed>>24)%95u))<<(8*k);
        }
        buf[i]=x;
    }
    for(unsigned off=1024;off+PAT<=N;off+=2048){
        for(unsigned j=0;j<8;j++){
            uint32_t x=0;
            for(unsigned k=0;k<4;k++)x|=(uint32_t)word[4*j+k]<<(8*k);
            buf[off/4+j]=x;
        }
    }
'''+code[end:]
    code=code.replace('    for(int i=0;i<ROUNDS;i++){','    unsigned outer=tick();\n    for(int i=0;i<ROUNDS;i++){')
    code=code.replace('    IO[4]=ROUNDS;', '    unsigned outer_end=tick();\n    IO[10]=outer; IO[11]=outer_end;\n    IO[4]=ROUNDS;')
    code=code.replace('IO[8]=sizeof(search_text)-1','IO[8]=N')
    flags=json.loads(read(src/'R11S/build.json'))
    flags=next(x['flags'] for x in flags if x['name']=='S13')
    if v==3:
        asm=read(basepath('R8C')/'sources/S3/main.S')
        mainloop=asm[asm.index('linear_scan_loop:'):asm.index('    # Full 32-byte match')]
        write(d/'scan.S','''.text
.globl search_round
search_round:
    mv a5,a0
    li a6,0x2000e000
    li a7,32736
    li t0,0
    li a0,0
    li a2,0
    lw a4,124(a6)
'''+mainloop.replace('s6, t1','zero, t1').replace('add t2, zero, t1','lui t2,0x20000\n    add t2,t2,t1').replace('t3, a6','t3, a4').replace('s4, t2','a6, t2').replace('lui t2,0x20000\n    add t2,t2,t1','add t2,a3,t1').replace('linear_scan_loop:', '    lui a3,0x20000\nlinear_scan_loop:')+'''
    andi t1,a0,1
    addi a0,a0,1
    bnez t1,pack
    mv a1,t0
    j linear_advance
pack:
    slli t1,t0,16
    or t1,t1,a1
    sw t1,0(a5)
    addi a5,a5,4
    j linear_advance
linear_round_done:
    andi t1,a0,1
    beqz t1,done
    lui t1,0xffff0
    or t1,t1,a1
    sw t1,0(a5)
done:
    ret
''')
        code=code[:code.index('static __attribute__')]+'extern unsigned search_round(volatile uint32_t *dest);\n'+code[code.index('_Static_assert(ROUNDS'):]
        flags.append('scan.S')
    write(d/'main.c',code)
    defs={'-DVARIANT':v,'-DROUNDS':n,'-DHITS':35 if t=='T2' else 16}
    flags=[f.split('=')[0]+'='+str(defs[f.split('=')[0]]) if f.split('=')[0] in defs else f for f in flags]
    return flags,0x3ff4,n

def decode_probe(d):
    write(d/'link.ld','OUTPUT_ARCH(riscv)\nENTRY(_start)\nSECTIONS { . = 0; .text : { *(.text) } }\n')
    lines=['.text','.globl _start','_start:', 'li a0,0x20001000','li a1,0x0123ff80','li a2,0xfffffff1']
    for fn in range(128):
        for lane in range(8):
            lines+=['li a3,0x55',f'.insn r 0x2b,{lane},{fn},a3,a1,a2','sw a3,0(a0)','addi a0,a0,4']
    lines+=['li a4,1','li a5,3','.insn r 0x2b,0,0,a4,a5,a4','.insn r 0x2b,0,1,a4,a4,a4',
            'sw a4,0(a0)','.insn r 0x2b,0,1,zero,a1,a2','sw zero,4(a0)','j skip',
            '.insn r 0x2b,0,0,a4,a1,a2','skip:','sw a4,8(a0)','lw a4,0(a0)',
            '.insn r 0x2b,0,0,a4,a4,zero','sw a4,12(a0)','j stop','.org 0x4ff4','stop: j stop']
    write(d/'main.S','\n'.join(lines)+'\n')
    return asmflags,0x4ff4,1

tasks={'A':[f'A{v}{direction}' for v in (0,1,2,4,5) for direction in 'ED'],
       'B':['POP_B2','POP_BF','F_B1','F_B3','POP_BF_NEW','F_B3_NEW'],
       'C':[f'S{v}_T{t}' for t in (2,1,3) for v in ([3,13,14,15] if t<3 else [13,14])]}
def firmware(group):
    dest=out/('R14'+group)
    root=dest/'engine/table08'
    specs=[]
    matrix=[]
    for task in tasks[group]+(['decode'] if group=='B' else []):
        defs=['BASE_MODE']
        if group=='B':defs+=['R6_POP','R13_IDX4']
        if task.startswith('A2'):defs+=['R13_IDX4']
        if task.startswith(('A4','A5')):defs+=['R14_LX']
        variants={}
        for diag in ([False] if task=='decode' else [True,False]):
            img=task+('_diag' if diag else '')
            d=root/'sources'/img
            d.mkdir(parents=True,exist_ok=True)
            if task=='decode':
                flags,park,n=decode_probe(d)
            else:
                flags,park,n={'A':aes,'B':bench_b,'C':search}[group](d,task,diag)
            spec=dict(dir=img,name=img,flags=flags,park=park)
            specs.append(spec)
            data,hx=compile_one(d,spec,d)
            if task.startswith('A0') and not diag:
                old=basepath('R4')/'images'/('FW02.bin' if task.endswith('E') else 'FW03.bin')
                assert data==old.read_bytes(),(task,len(data),len(old.read_bytes()),next((i for i,(a,b) in enumerate(zip(data,old.read_bytes())) if a!=b),None))
            if group=='B' and not task.endswith('NEW') and task!='decode':
                ref=basepath('R6A' if task.startswith('POP') else 'R13F')/'images'/(img.split('_',1)[1]+'.bin')
                assert data==ref.read_bytes(),task
            (root/'images').mkdir(exist_ok=True)
            (root/'images'/(img+'.bin')).write_bytes(data)
            (root/'images'/(img+'.hex')).write_bytes(hx)
            variants['smoke' if diag else 'formal']=dict(img=img,park=park,rounds=n)
        if task!='decode':
            matrix.append(dict(id=task,defs=defs,**variants))
        else:
            for tag,ext in [('BASE',[]),('BF',['R6_POP']),('IDX',['R13_IDX4']),('DUAL',['R6_POP','R13_IDX4'])]:
                matrix.append(dict(id='DECODE_'+tag,defs=['BASE_MODE']+ext,smoke=variants['formal']))
        print(task,'ok',flush=True)
    dump(dest/'build.json',specs)
    dump(dest/'config/tasks.json',matrix)

if __name__=='__main__':
    for g in sys.argv[1:]:firmware(g)
