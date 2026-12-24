from pathlib import Path
import json,re,hashlib,shutil
from audit import inputs
here=Path(__file__).resolve().parent
author=Path(r'D:\project\RISCV-63300\三方测试\Repo_Fanglongrui\test\benchmarks')
def create(d,k,diag):
    d.mkdir(parents=True)
    g=k[0]
    fw,fn,item,paper,perf={'Q':('FW08','qsort',9,6400000,'0.40s/次'),'D':('FW13','dijkstra',17,950000,'59ms/次'),'P':('FW14','patricia',18,600,'26.7k次/s')}[g]
    old=here.parent/'R5split/stage/R5A/engine/table08/sources'/fw
    def put(n,t):(d/n).write_bytes(t.encode())
    for f in ('start.S','common.h'):shutil.copyfile(old/f,d/f)
    ld=(old/'board.ld').read_text().replace(' .end 0x3f0 : { *(.end) }','')
    ld=ld.replace('_data_lma = .;','_data_lma = .;\n .end 0x3ff0 : { *(.end) }\n ASSERT(_data_lma + SIZEOF(.data) <= 0x3ff0, "ROM overlap")')
    ld=re.sub(r' \.end 0x5f0 : .*','',ld)
    if g=='P':ld=ld.replace('0x20004000','0x2000c400').replace('0x2000c000','0x2000d800')
    put('board.ld',ld)
    src=author/(fn+'.c')
    orig=src.read_text(encoding='utf-8-sig')
    meta={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in [src,author/'benchmark.h',author/'Makefile',next(old.glob('*.c'))]}
    meta['source']='Repo_Fanglongrui/test/benchmarks/'+src.name
    put('provenance.json',json.dumps(meta,indent=2))
    code=(here/(fn+'.c')).read_text(encoding='utf8')
    if g=='Q':
        cmp=orig[orig.index('static int qsort_cmp'):orig.index('#define QSORT_SIZE')]
        code=code.replace('/*AUTHOR_CMP*/',cmp)
        assert '0x9E3779B9' in orig and '0x85EBCA6B' in orig
    if g=='D':
        fifo=orig[orig.index('#define NUM_NODES'):orig.index('#define DIJ_PATHS')]
        fifo=fifo.replace('if (q_count >= QSIZE) return;', 'if (q_count >= QSIZE) {ok=0;return;}')
        assert '#define QSIZE 256' in fifo
        fifo=fifo.replace('#define QSIZE 256','#define QSIZE 512')
        code=code.replace('/*AUTHOR_FIFO*/',fifo)
    if g=='P':
        table=orig[orig.index('static const unsigned long pat_test_keys'):orig.index('#define NUM_PAT_KEYS')]
        code=code.replace('/*AUTHOR_KEYS*/',table)
        code=code.replace('/*AUTHOR_TYPES*/',orig[orig.index('#define PAT_MAX_NODES'):orig.index('static ptree pat_nodes')])
    put('main.c',code)
    n,counts,_,_ = inputs(k,diag)
    rounds=len(counts)
    magic=0x52390000+item
    flags='-march=rv32im -mabi=ilp32 -O2 -mcmodel=medany -fno-pic -fno-section-anchors -ffunction-sections -fdata-sections -ffreestanding -fno-builtin -msmall-data-limit=0 -nostdlib -Wl,--no-relax,--gc-sections -Tboard.ld start.S main.c'.split()
    flags+=['-DBOARD_MAGIC='+str(magic),'-DVARIANT='+k[1],'-DROUNDS='+str(rounds),'-DUNITS='+str(n),'-DDIAG='+str(int(diag))]
    if k in ('Q5','Q7','P7','P8','P9'):flags.append('-lc_nano')
    elif g=='Q' or k in ('P5','P6'):flags.append('-lc')
    flags.append('-lgcc')
    return dict(id=k,mode='bench',park=0x3ff4,pop=False,ref=fw,check=dict(M0=magic,M4=rounds,M5=1,M6=n,M7=int(k[1])),items=[[item,'M3',n,paper,perf]]),flags
