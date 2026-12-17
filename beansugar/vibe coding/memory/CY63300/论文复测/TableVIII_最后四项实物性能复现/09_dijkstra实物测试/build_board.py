from pathlib import Path as P
import subprocess as sp, re, json, struct, os
import common_rv32im_tools as T

T.WORK=P(__file__).resolve().parent
os.chdir(T.WORK)
flags=['-march=rv32im','-mabi=ilp32','-O2','-mcmodel=medany','-fno-section-anchors',
       '-fno-pic','-ffreestanding','-fno-builtin','-msmall-data-limit=0','-fstack-usage']
src=P('common.h')
original=src.read_text()
if 'BOARD_MAGIC' not in original:
    original=original.replace('#define IO ((volatile uint32_t*)0x30000000u)\n#define ctrl(x) (IO[0]=(x))',
                              '#define IO ((volatile uint32_t*)0x2000f000u)\n#define ctrl(x) ((void)0)')
    original=original.replace('IO[1]=hash; IO[2]=cycles; ctrl(ok?16:0xdead);',
                              'IO[2]=hash; IO[3]=cycles; IO[5]=ok; IO[0]=BOARD_MAGIC;')
    src.write_text(original)
hashes={'09':0xeeb599e5,'10':0x46d30985,'17':0xa76ce559,'18':0xd1d5debb}
def run(prog,*args):
    return T.run_cmd([T.PREFIX+prog,*map(str,args)])
def build(k):
    magic=0x54423800+int(k)
    d=P(k)
    d.mkdir(exist_ok=True)
    host=d/'pc.exe'
    T.run_cmd(['gcc','-DHOST','-O2',k+'.c','-o',str(host)])
    pc=T.run_cmd([str(host.resolve())])
    (d/'pc.log').write_text(pc)
    assert f'ok=1 checksum=0x{hashes[k]:08x}' in pc
    opts=[*flags,f'-DBOARD_MAGIC={magic}']
    asm=d/'compiler.s'
    run('gcc',*opts,'-S',k+'.c','-o',asm)
    obj=d/'symbols.o'
    run('gcc',*opts,'-c',asm,'-o',obj)
    ram=set(re.findall(r'^\w+\s+[bBdD]\s+(\S+)$',run('nm',obj),re.M))
    def fix(m):
        reg,sym=m.groups()
        return f'\tlui {reg},%hi({sym})\n\taddi {reg},{reg},%lo({sym})' if sym.split("+")[0].split("-")[0] in ram else m[0]
    patched=d/'board.s'
    code=re.sub(r'(?m)^\s*lla\s+(\w+),([^\s]+)',fix,asm.read_text())
    def mem(m):
        op,reg,sym,tmp=m.groups()
        return f'\tlui {tmp},%hi({sym})\n\t{op} {reg},%lo({sym})({tmp})' if sym.split("+")[0].split("-")[0] in ram else m[0]
    code=re.sub(r'(?m)^\s*(sw|lw)\s+(\w+),([^\s,()]+),(\w+)\s*$',mem,code)
    code=re.sub(r'(?m)^\s*(lw)\s+(\w+),([^\s,()]+)\s*$',lambda m:mem(re.match(r'(\w+) (\w+),([^,]+),(\w+)',f'{m[1]} {m[2]},{m[3]},{m[2]}')),code)
    patched.write_text(code)
    elf,bin=d/'board.elf',d/'board.bin'
    ld=d/'board.ld'
    def link(tail):
        ld.write_text('''ENTRY(_start)
SECTIONS {
 . = 0;
 .text : { *(.init) *(.text*) }
 .rodata : { *(.rodata*) . = ALIGN(4); }
 _data_lma = .;
 .data 0x20004000 : AT(_data_lma) {
 _data_start = .; *(.data*) *(.sdata*) . = ALIGN(4); _data_end = .;
 }
 .bss (NOLOAD) : {
 _bss_start = .; *(.bss*) *(.sbss*) *(COMMON) . = ALIGN(4); _bss_end = .;
 }
 ASSERT(_bss_end <= 0x2000c000, "insufficient stack reserve")
 .end '''+hex(tail)+''' : { *(.end) }
}''')
        run('gcc',*flags,'-nostdlib','-Wl,--no-relax,-Map='+str(d/'board.map'),'-T',ld,'start.S',patched,'-lgcc','-o',elf)
        run('objcopy','-O','binary','--gap-fill=0',elf,bin)
    link(0x2000-16)
    syms={n:int(a,16) for a,n in re.findall(r'(?m)^(\w+)\s+\w\s+(\S+)$',run('nm',elf))}
    size=((syms['_data_lma']+syms['_data_end']-syms['_data_start']+16+511)//512)*512
    link(size-16)
    dis=d/'board.dis'
    dis.write_text(run('objdump','-d',elf))
    audit=T.static_audit_revc(bin,dis,size)
    (d/'audit.json').write_text(json.dumps(audit,indent=2))
    assert audit['all_ok'],audit
    park=size-12
    (d/'board.hex').write_text(''.join(f'{w:08x}\n' for w, in struct.iter_unpack('<I',bin.read_bytes())))
    for base in (0,0x80000,0x100000):
        j=T.run_iss(bin.resolve(),base,park)
        (d/f'iss_{base:x}.json').write_text(json.dumps(j,indent=2))
        assert [j['mb'][x] for x in (0,1,2,5)]==[magic,base,hashes[k],1],j
    print(k,size,'bytes',syms['_bss_end']-0x20004000,'static RAM',flush=True)

if __name__=='__main__':
    for k in os.sys.argv[1:] or hashes:
        build(k)

