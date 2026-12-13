from build import *
def program(mode):
 rom=[];events=[]
 def add(i,label='',obj=-1):
  if label:events.append((4*len(rom),label,obj))
  rom.append(i)
 def imm(d,n,s=0):add((n<<20)|(s<<15)|(d<<7)|19)
 def alloc(d,i,label):add(2<<20|1<<15|1<<12|d<<7|11,label,i)
 def free(i,label='A',reg=None):add(((reg or (i+3))<<15)|2<<12|11,label,i)
 def mem(i,label,wr,reg=None,data=21,off=0):
  x=reg or i+3
  add((x<<15)|(2<<12)|((data<<20)|(off<<7)|35 if wr else (off<<20)|(24<<7)|3),label,i)
 imm(1,64 if mode=='size64' else 16);imm(2,1)
 test=mode in ['read','write']
 if test:
  imm(21,101);imm(22,202);imm(23,303);imm(24,404)
 for i in range(9):alloc(i+3,i,'init')
 if test:
  imm(18,0,3)
  for i in range(9):
   for off in range(0,16,4):
    mem(i,'write',True,off=off);mem(i,'read',False,off=off)
 order=list(range(9))
 if mode=='reverse':order.reverse()
 if mode=='swap':order[0],order[1]=1,0
 if mode.startswith('depth'):
  order.insert(int(mode[5:]),order.pop())
 for i in order[:8]:free(i)
 if test:
  for i in range(8):
   if mode=='read':imm(24,404)
   mem(i,'U8',mode=='write',data=23);mem(8,'resume',False)
 free(order[-1],'B')
 if mode=='read':imm(24,404)
 if test:mem(0,'U1',mode=='write',data=23)
 alloc(19,order[0],'C')
 if test:
  mem(0,'newW',True,19,22);mem(0,'newR',False,19)
  for off in range(0,16,4):
   if mode=='read':imm(24,404)
   mem(0,'GEN',mode=='write',18,23,off);mem(0,'after',False,19,off=off)
  mem(0,'resumeW',True,19,23);mem(0,'resumeR',False,19)
  free(0,'refree',19);free(0,'double',19);alloc(20,1,'recover')
 imm(31,123)
 return rom,events
def run(f,mode,count):
 p=f/mode;p.mkdir(exist_ok=True)
 rom,events=program(mode)
 (p/'rom.hex').write_text(''.join(f'{i:08x}\n' for i in rom))
 (p/'events.csv').write_text('pc,label,obj\n'+''.join(f'{pc},{label},{obj}\n' for pc,label,obj in events))
 cmd=['vvp','../sim.vvp','+N='+str(len(rom)),'+R='+str(count)]+(['+WAVE'] if count==1 else [])
 (p/'command.txt').write_text(subprocess.list2cmdline(cmd))
 with (p/'raw.log').open('wb') as log:subprocess.run(cmd,cwd=p,stdout=log,stderr=log,timeout=240,check=True)
 print(p,count,flush=True)
if __name__=='__main__':
 out=Path(sys.argv[1]);make(out)
 for kind in ['wrapper','direct']:
  f=compile(out,kind,kind=='direct')
  for mode in ['write','read','reverse','swap','size64','wave','main']:run(f,mode,int(sys.argv[2]) if mode=='main' else 1)
