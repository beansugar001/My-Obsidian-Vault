from pathlib import Path
import re
here=Path(__file__).resolve().parent
base=here.parent/'R5split/stage/R5A/engine/table08'
original=next((base/'sources/FW04').glob('*.S')).read_text(encoding='utf8')
def change(src,enc,expanded,index):
    name='enc' if enc else 'dec'
    first=src.index('    addi  t4, s3,',src.index(name+'_blk_loop:'))
    top=src.index(name+'_r2:',first)+len(name+'_r2:')
    back=src.index('    addi  t4, t4,',top)
    end=src.index('\n',src.index('    bnez  t5, '+name+'_r2',back))
    pair=src[top:back]
    if index:
        # Replace only the three integer instructions forming an address.
        # lane 0 is least significant. Each original lw stays in place.
        for rs in ('a0','a1'):
            for lane in range(4):
                rd='t0' if lane==3 else 't1'
                a='s'+str(7-lane)
                shift=['slli  t1, '+rs+', 2','srli  t1, '+rs+', 6','srli  t1, '+rs+', 14','srli  t0, '+rs+', 24'][lane]
                mask='slli  t0, t0, 2' if lane==3 else 'and   t1, t1, a7'
                pattern=shift+'\n    '+mask+'\n    add   '+rd+', '+a+', '+rd
                assert pair.count(pattern)==1
                pair=pair.replace(pattern,f'.insn r 0x2b, {lane}, 1, {rd}, {rs}, {a}  # idx4 lane {lane}')
    if not expanded:return src[:top]+pair+src[back:]
    lines=[]
    for i in range(8):
        delta=4+8*i if enc else 60-8*i
        lines.append(re.sub(r'(\d+)\(t4\)',lambda m:str(int(m[1])+delta)+'(s3)',pair))
    return src[:first]+'    # Full 16 rounds. Same P words and order.\n'+''.join(lines)+src[end:]
def create(d,k,diag):
    d.mkdir(parents=True)
    idx=k in ['B2','B3'];unroll=k in ['B1','B3']
    n=1 if diag else 120
    park=0x3ff4 if unroll else 0x17f4
    data=original
    if idx or unroll:
        for enc in [True,False]:data=change(data,enc,unroll,idx)
    if unroll:data=data.replace('0x17F4','0x3FF4')
    if diag:
        data,num=re.subn(r'(li\s+(?:t0|s11), )120\b',r'\g<1>1',data)
        assert num==3
    assert data.count('.insn r')==((128 if unroll else 16) if idx else 0)
    (d/'main.S').write_bytes(data.encode())
    (d/'link.ld').write_text('OUTPUT_ARCH(riscv)\nENTRY(_start)\nSECTIONS { . = 0; .text : { *(.text) } .rodata.tbl : { *(.rodata.tbl) } .text.park '+hex(park-4)+' : { *(.text.park) } }\n')
    flags='-march=rv32im -mabi=ilp32 -nostdlib -nostartfiles -Wl,--no-relax -Tlink.ld main.S'.split()
    chk=dict(M0=0x42463234,M2=16384,M3=n,M4=n,M12=park,M15=0x42463234,E1=1,E2=n,E6=n,E14=0,E15=0x42463234)
    return dict(id=k,mode='bench',park=park,idx=idx,ref='FW04',check=chk,items=[[4,'E5',16384*n,40,'0.40MB/s'],[5,'E9',16384*n,42,'0.38MB/s']]),flags
