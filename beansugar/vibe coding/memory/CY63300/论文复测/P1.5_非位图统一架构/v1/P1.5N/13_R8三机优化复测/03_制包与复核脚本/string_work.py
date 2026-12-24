from search_audit import reference,comparisons
import re
def make_search(d,k,diag,parent):
    original=next((parent/'engine/table08/sources/FW07').glob('*.S')).read_text(encoding='utf8')
    count=1 if diag else 250
    # Preserve FW07's generator, checksum, backwards equality check and primary timer.
    # Record all offsets in the space between the text and stack. Use one search per pass.
    src=original[:original.index('    # ALGO 2')]
    src+=original[original.index('    # Finalize RevC mailbox'):]
    src=re.sub(r'\b250\b',str(count),src)
    src=src.replace('    rdcycle s8','    li s7, 0x20009000\n    rdcycle s8',1)
    src=src.replace('    bgez  a3, 6f','    sw t0, 0(s7)\n    addi s7, s7, 4\n    bgez  a3, 6f')
    if k!='S0':
        src=src[:src.index('    # Build skip')]+src[src.index('    # Scan full text'):]
        src=src[:src.index('bmh_skip:')]+'''bmh_skip:
    addi t0, t0, 1
    j bmh_scan_loop

'''+src[src.index('bmh_round_done:'):]
        src=src.replace('Boyer-Moore-Horspool (MiBench / Repo standard)','linear candidate positions, compare from end')
        src=src.replace('Includes skip[256] build per round','No shift table').replace('bmh_', 'linear_').replace('Save BMH (with per-round skip init)','Save linear search').replace('incl skip build','no skip table')
    if k in ('S2','S3'):
        def replace(src,tag,reg):
            i=src.index('    srli  t2, t1, 2',src.index(tag))
            j=src.index('\n',src.index('    andi  '+reg+', '+reg+', 0xFF',i))
            return src[:i]+'    add t2, s6, t1\n    lbu '+reg+', 0(t2)'+src[j:]
        src=replace(src,'linear_scan_loop:','t3')
        src=replace(src,'linear_inner:','t4')
    if k=='S3':
        # Move the only bounds test to the back edge. Position 0 is legal for
        # this fixed nonempty 32 KiB input. Non-matches go straight to advance.
        src=src.replace('    bgt   t0, a7, linear_round_done\n','')
        start=src.index('    bne   t3, a6, linear_skip')
        stop=src.index('    # Match on last char',start)
        src=src[:start]+'''    beq t3, a6, verify_prefix
linear_advance:
    addi t0, t0, 1
    ble t0, a7, linear_scan_loop
    j linear_round_done
verify_prefix:
'''+src[stop:]
        src=src.replace('    bne   t4, t6, linear_skip','    bne   t4, t6, linear_advance')
        start=src.index('    addi  t0, t0, 1',src.index('    xor   a1, a1, t6'))
        src=src[:start]+'    j linear_advance\n\n'+src[src.index('linear_round_done:',start):]
        assert 'linear_skip' not in src and 'bgt   t0, a7' not in src
    d.mkdir(parents=True)
    (d/'main.S').write_bytes(src.encode())
    (d/'link.ld').write_bytes(b'OUTPUT_ARCH(riscv)\nENTRY(_start)\nSECTIONS { . = 0; .text : { *(.text) } }\n')
    data,positions,h=reference()
    t=dict(id=k,mode='bench',park=0x5f4,pop=False,ref='FW07',
           check=dict(M0=0x53533238,M2=len(data),M3=count,M4=count,M5=h,M9=1,M10=1,M11=4,
                      M15=0x53533238,E0=16,E1=16*count,E2=h,E3=comparisons(data,k=='S0'),
                      E4=positions[0],E5=positions[-1],E15=0x53533238),
           items=[[8,'M8',32768*count,10.0,'1.6MB/s']])
    return t,'-march=rv32im -mabi=ilp32 -nostdlib -nostartfiles -Wl,--no-relax -Tlink.ld main.S'.split()
