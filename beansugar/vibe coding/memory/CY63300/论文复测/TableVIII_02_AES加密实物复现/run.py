from pathlib import Path as P
import os,struct,subprocess as sp,sys,re,json,concurrent.futures as cf
os.chdir(P(__file__).resolve().parent)
prefix='D:/project/tools/xpack-riscv-none-embed-gcc-8.3.0-2.3/bin/riscv-none-embed-'
os.environ['PATH']='D:/project/tools/iverilog-msys2-v12/ucrt64/bin;'+os.environ['PATH']
def run(log,*args):
 with open(log,'w',encoding='utf8') as f:
  print(sp.list2cmdline(list(map(str,args))),file=f,flush=True)
  sp.run(args,stdout=f,stderr=sp.STDOUT,check=True)
 return P(log).read_text('utf8',errors='replace')
def build(n,size):
 base=f'r{n}_{size}'
 run(base+'.build',prefix+'gcc','-march=rv32im','-mabi=ilp32','-nostdlib','-Wl,-Ttext=0,-e,_start,--no-relax','-DREPS='+str(n),'-DSIZE='+str(size),'aes.S','-o',base+'.elf')
 dis=run(base+'.dis',prefix+'objdump','-d','-M','no-aliases',base+'.elf')
 run(base+'.copy',prefix+'objcopy','-O','binary',base+'.elf',base+'.bin')
 raw=P(base+'.bin').read_bytes()
 park=len(raw)-436
 assert len(raw)<=2048 and raw[:4]==struct.pack('<I',0x497) and raw[park-4:park+4]==struct.pack('<II',0x4000ef,0x6f)
 print(base,len(raw),park,flush=True)
 page=raw.ljust(2048,b'\xff')
 def hexout(file,data):P(file).write_text(''.join('%08x\n'%x for x in struct.unpack('<%dI'%(len(data)//4),data)))
 hexout(base+'.hex',page)
 hexout(base+'.expected',P(f'b{n}.bin').read_bytes()[:size])
 return base,park
def sim(arg):
 n,size,name=arg
 base=f'r{n}_{size}'
 park=P(base+'.bin').stat().st_size-436
 log=run(base+name+'.log','vvp',name+'.vvp','+park=%x'%park,'+base='+base,'+n='+str(n),'+words='+str(size//4))
 assert 'PASS ' in log
 print(base,name,log.split('PASS ')[1].splitlines()[0],flush=True)
if __name__=='__main__':
 if 'build' in sys.argv:
  P('sbox.bin').write_bytes(bytes(int(i,16) for i in re.findall(r'0x(..)',P('aes_common.h').read_text().split('AES_SBOX[256] = {')[1].split('}')[0])))
  assert P('sbox.bin').stat().st_size==256
  for n,size in [(140,16384),(1,32),(1,16384),(2,16384),(3,16384)]:build(n,size)
  for name,path in [('std','D:/project/tools/tinyriscv-master/rtl'),('tag','D:/project/RISCV-63300/三方测试/Repo_Fanglongrui/rtl')]:
   root=P(path)
   files=sorted((root/'core').glob('*.v'))+[x for x in sorted((root/'utils').glob('*.v')) if not x.name.startswith('full_handshake')]
   if name=='tag':files.append(root/'perips/plm.v')
   run(name+'.build','iverilog','-g2012','-s','tb','-I',root/'core','-I',root/'utils',*(['-DTAGGED'] if name=='tag' else []),'-o',name+'.vvp','tb.sv',*files)
 with cf.ThreadPoolExecutor(6) as pool:
  list(pool.map(sim,[(int(i) or 1,16384 if int(i) else 32,k) for i in sys.argv[1:] if i.isdigit() for k in ['std','tag']]))
