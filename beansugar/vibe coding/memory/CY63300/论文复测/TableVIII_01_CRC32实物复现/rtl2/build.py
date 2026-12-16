import os,struct,zlib,subprocess as sp,hashlib,re,concurrent.futures as cf,json
from pathlib import Path as P
os.chdir(P(__file__).resolve().parent)
prefix='D:/project/tools/xpack-riscv-none-embed-gcc-8.3.0-2.3/bin/riscv-none-embed-'
os.environ['PATH']='D:/project/tools/iverilog-msys2-v12/ucrt64/bin;'+os.environ['PATH']
def run(log,*args):
 with open(log,'w',encoding='utf8') as f:
  print(sp.list2cmdline(list(map(str,args))),file=f,flush=True)
  sp.run(args,stdout=f,stderr=sp.STDOUT,check=True)
 return P(log).read_text('utf8',errors='replace')
data=b''.join(struct.pack('<I',((i*0x04030201)&0xffffffff)^0xa55a1234) for i in range(8192))
P('block.bin').write_bytes(data)
ref=zlib.crc32(data*250)
run('version.log',prefix+'gcc','--version')
for n in [250,2]:
 base='crc'+str(n)
 P(base+'.S').write_text(P('crc.S').read_text().replace('li s5,250','li s5,'+str(n)))
 run(base+'.build',prefix+'gcc','-march=rv32im','-mabi=ilp32','-nostdlib','-Wl,-Ttext=0,-e,_start,--no-relax',base+'.S','-o',base+'.elf')
 dis=run(base+'.dis',prefix+'objdump','-d','-M','no-aliases',base+'.elf')
 run(base+'.copy',prefix+'objcopy','-O','binary',base+'.elf',base+'.bin')
 raw=P(base+'.bin').read_bytes()
 park=len(raw)-4
 assert len(raw)<=512 and raw[:4]==struct.pack('<I',0x497) and raw[-8:]==struct.pack('<II',0x4000ef,0x6f) and not re.search(r'\s(lb|lh|lbu|lhu|sb|sh)\s',dis)
 page=raw.ljust(512,b'\xff')
 if n==250:
  full=page
  P('candidate_page.bin').write_bytes(page)
  print(len(raw),hex(ref),hashlib.sha256(page).hexdigest(),flush=True)
 else:
  assert sum(a!=b for a,b in zip(struct.unpack('<128I',full),struct.unpack('<128I',page)))==1
  P('firmware.hex').write_text(''.join('%08x\n'%x for x in struct.unpack('<128I',page)))
def sim(pair):
 name,path=pair
 root=P(path)
 files=sorted((root/'core').glob('*.v'))+[x for x in sorted((root/'utils').glob('*.v')) if not x.name.startswith('full_handshake')]
 if name=='tag':files.append(root/'perips/plm.v')
 run(name+'.build','iverilog','-g2012','-s','tb','-I',root/'core','-I',root/'utils',*(['-DTAGGED'] if name=='tag' else []),'-o',name+'.vvp','tb.sv',*files)
 log=run(name+'.log','vvp',name+'.vvp','+park=%x'%park)
 mb=[int(x,16) for x in re.findall('MB [0-8] (........)',log)]
 assert 'DONE' in log and mb[:6]==[0x43524331,0,32768,2,2,zlib.crc32(data*2)] and mb[7]-mb[6]==mb[8]>0
 print(name,mb,flush=True)
 return mb
with cf.ThreadPoolExecutor(2) as pool:
 result=list(pool.map(sim,[('std','D:/project/tools/tinyriscv-master/rtl'),('tag','D:/project/RISCV-63300/三方测试/Repo_Fanglongrui/rtl')]))
P('rtl.json').write_text(json.dumps(dict(sha=hashlib.sha256(full).hexdigest(),crc=ref,mb=result)))
