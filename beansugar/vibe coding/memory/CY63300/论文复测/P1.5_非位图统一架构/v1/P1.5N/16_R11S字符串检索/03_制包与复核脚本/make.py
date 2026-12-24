from pathlib import Path
import json,hashlib,shutil
from audit import doc,ref,scale
here=Path(__file__).resolve().parent
def create(d,k,diag):
    d.mkdir(parents=True)
    old=here.parent/'R5split/stage/R5A/engine/table08/sources/FW08'
    for f in ['start.S','common.h']:shutil.copyfile(old/f,d/f)
    sh=here/'author.c'
    assert hashlib.sha256(sh.read_bytes()).hexdigest()==doc['sha256']
    public=sh.read_text(encoding='utf-8-sig')
    code=public[public.index('static const char search_text'):public.index('#define SS_ITERATIONS')]
    ld=(here/'board.ld').read_text(encoding='ascii')
    if k=='S13':ld=ld.replace('0x2000d800','0x2000c800').replace('0x2000da00','0x2000d000')
    (d/'board.ld').write_text(ld,encoding='ascii')
    (d/'main.c').write_text((here/'search.c').read_text(encoding='ascii').replace('/*PUBLIC_CODE*/',code),encoding='ascii')
    n=scale(k,diag)
    hits=len(ref(k))
    m=0x52313108
    flags='-march=rv32im -mabi=ilp32 -O2 -mcmodel=medany -fno-pic -fno-section-anchors -ffunction-sections -fdata-sections -ffreestanding -fno-builtin -msmall-data-limit=0 -nostdlib -Wl,--no-relax,--gc-sections -Tboard.ld start.S main.c'.split()
    flags+=['-DBOARD_MAGIC='+str(m),'-DVARIANT='+k[1:],'-DROUNDS='+str(n),'-DHITS='+str(hits),'-lgcc']
    u=n*(20 if k=='S4' else 1 if k=='S5' else 32768)
    return dict(id=k,mode='bench',park=0x3ff4,pop=False,ref='Stringsearch',
        check=dict(M0=m,M4=n,M5=1,M6=n*hits,M7=int(k[1:]),M8=939,M9=32),
        items=[[8,'M3',u,10 if k not in ('S4','S5') else None,'1.6MB/s' if k not in ('S4','S5') else '']]),flags
