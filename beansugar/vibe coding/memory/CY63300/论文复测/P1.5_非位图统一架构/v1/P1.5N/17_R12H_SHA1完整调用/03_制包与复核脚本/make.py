from pathlib import Path
import re,hashlib,shutil,struct
from audit import reference
here=Path(__file__).resolve().parent
old=here.parent/'R5split/stage/R5A/engine/table08/sources'
fw=next((old/'FW05').glob('sha1*.S')).read_text()
def c_core():
    source=(here/'author.c').read_bytes()
    assert hashlib.sha256(source).hexdigest()=='72f1504e86fafd3c11a5ba7837d9baa13769b0933f6b4de4395eaf1955575697'
    txt=source.decode('utf8').replace('\r','')
    txt=txt[txt.index('#define f1'):txt.index('static void sha_init')]
    txt=txt.replace('static void sha_transform(SHA_INFO *sha_info)','static NI void transform(word *state,const word *data)')
    txt=txt.replace('SHA_LONG','word').replace('sha_info->digest','state').replace('sha_info->data[i]','loadBE((const byte *)data+4*i)')
    txt=txt.replace('W[i] = W[i-3] ^ W[i-8] ^ W[i-14] ^ W[i-16];','W[i] = ROT32((W[i-3] ^ W[i-8] ^ W[i-14] ^ W[i-16]),1);')
    assert 'ROT32((W[i-3]' in txt
    return txt
def asm_core(wide):
    # FW05 standard compression routine. Preserve ABI and decode incoming bytes.
    prefix=fw[fw.index('# 5-round'):fw.index('_start:')]
    core=fw[fw.index('    # Expand W'):fw.index('    addi s10, s10, 64')]
    tail=fw[fw.index('p_xor_loop:'):]
    pack='''
    lbu t3,0(t0)
    lbu t4,1(t0)
    lbu t5,2(t0)
    lbu t6,3(t0)
    slli t3,t3,24
    slli t4,t4,16
    slli t5,t5,8
    or t3,t3,t4
    or t5,t5,t6
    or t3,t3,t5
    sw t3,0(t1)
'''
    step=16 if wide else 4
    load=''.join(re.sub(r'(\d)\(t([01])\)',lambda m:str(int(m[1])+off)+'(t'+m[2]+')',pack) for off in range(0,step,4))
    return '.section .text,"ax"\n.option norvc\n'+prefix+'''
.globl transform
transform:
    addi sp,sp,-336
    sw s2,320(sp)
    sw s3,324(sp)
    sw s11,328(sp)
    sw ra,332(sp)
    mv s2,sp
    mv s3,a0
    la s11,sha1_consts
    mv t0,a1
    mv t1,s2
    addi t2,s2,64
decode_be:
'''+load+f'''
    addi t0,t0,{step}
    addi t1,t1,{step}
    bne t1,t2,decode_be
'''+core+'''
    lw s2,320(sp)
    lw s3,324(sp)
    lw s11,328(sp)
    lw ra,332(sp)
    addi sp,sp,336
    ret
'''+tail

def create(d,k,diag):
    d.mkdir(parents=True)
    n=1 if diag else 70
    if k=='H0':
        shutil.copyfile(old/'FW05/link.ld',d/'link.ld')
        shutil.copyfile(old/'FW05/park.S',d/'park.S')
        (d/'main.S').write_text(fw.replace('li s8, 70','li s8, '+str(n)),encoding='ascii')
        flags='-march=rv32im -mabi=ilp32 -nostdlib -nostartfiles -Wl,--no-relax -Tlink.ld main.S park.S'.split()
        park=0x5f4
        magic=0x53484132
    else:
        shutil.copyfile(old/'FW08/start.S',d/'start.S')
        shutil.copyfile(here/'board.ld',d/'board.ld')
        src=(here/'main.c').read_text(encoding='ascii')
        (d/'main.c').write_text(src.replace('/*AUTHOR_TRANSFORM*/',c_core() if k=='H1' else ''),encoding='ascii')
        flags='-march=rv32im -mabi=ilp32 -O2 -mcmodel=medany -fno-pic -fno-section-anchors -ffunction-sections -fdata-sections -ffreestanding -fno-builtin -msmall-data-limit=0 -nostdlib -Wl,--no-relax,--gc-sections -Tboard.ld start.S main.c'.split()
        if k!='H1':
            (d/'core.S').write_text(asm_core(k=='H5'),encoding='ascii')
            flags+=['core.S']
        flags+=['-DVARIANT='+k[1:],'-DROUNDS='+str(n),'-lgcc']
        park=0x3ff4
        magic=0x48313206
    check=dict(M0=magic,M2=32768,M3=n,M4=n,M12=park,M15=magic)
    check.update({'E'+str(i):v for i,v in enumerate(struct.unpack('>5I',reference()[1]))})
    return dict(id=k,mode='bench',park=park,pop=False,ref='SHA1',check=check,items=[[6,'M8',32768*n,48,'0.33MB/s']]),flags
