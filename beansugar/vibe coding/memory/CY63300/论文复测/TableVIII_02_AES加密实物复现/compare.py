from run import *
import csv
out=[]
run('copy.build',prefix+'gcc','-march=rv32im','-mabi=ilp32','-O2','-fno-builtin','-c','copy.c','-o','copy.o')
run('gcc_version.log',prefix+'gcc','--version')
run('iv_version.log','iverilog','-V')
run('start.build',prefix+'gcc','-march=rv32im','-mabi=ilp32','-c','start.S','-o','start.o')
for o in ['O2','O1','O3','Os','O2key']:
 flags=['-march=rv32im','-mabi=ilp32','-'+o[:2]]
 src='mb_02_aes_enc.c'
 if o.endswith('key'):
  src='with_expansion.c'
  P(src).write_text(P('mb_02_aes_enc.c').read_text().replace('uint64_t c0 = cy_read_cycle64();','uint64_t c0 = cy_read_cycle64();\n    aes128_key_expand(key, g_rk);'))
 run(o+'.build',prefix+'gcc',*flags,'-ffunction-sections','-fdata-sections','-c',src,'-o',o+'.o')
 run(o+'.link',prefix+'gcc',*flags,'-nostdlib','-T','link_cy63300.lds','-Wl,--gc-sections','start.o',o+'.o','copy.o','-lgcc','-o',o+'.elf')
 run(o+'.copy',prefix+'objcopy','-O','binary',o+'.elf',o+'.bin')
 run(o+'.dis',prefix+'objdump','-d',o+'.elf')
 b=P(o+'.bin').read_bytes()
 P(o+'.hex').write_text(''.join('%08x\n'%int.from_bytes(b[i:i+4],'little') for i in range(0,len(b),4)))
 log=run(o+'.log','vvp','tb_new_soc_runner.vvp','+HEX='+o+'.hex','+MAXCYC=200000')
 print(o,len(b),log[-220:],flush=True)
 match=re.search(r'pass=1 checksum=0x882b0f19 cycles=(\d+) units=128 aux0=0x3925841d',log)
 if match:out.append([o,len(b),int(match[1]),int(match[1])/128])
with open('compiler.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow(['version','bytes','cycles','cycles_per_byte']);w.writerows(out)
