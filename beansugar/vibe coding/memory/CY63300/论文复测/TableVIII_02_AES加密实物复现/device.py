import os,sys,json,hashlib,struct,re
from pathlib import Path as P
sys.dont_write_bytecode=True
here=P(__file__).resolve().parent
os.chdir(here)
def check(ok,reason='gate failed'):
 if not ok:raise RuntimeError(reason)
sha=lambda b:hashlib.sha256(b).hexdigest()
page=P('r140_16384.bin').read_bytes()
check(len(page)==1532 and sha(page)=='fa92cded13845f487a7dcc30c3f834ec1eb50822554e20b168c0fd969867499e')
expected=P('b140.bin').read_bytes()
check(sha(expected)=='4f9c58ff16c27b52d833c7f3e1784678ed03e45bd59ff9a492cb5815e4e1b02d')
cmd='''
 dump_image "@OUT@/a.bin" 0x2000F000 180
 dump_image "@OUT@/b.bin" 0x2000F000 180
 dump_image "@OUT@/image.bin" 0 1536
 dump_image "@OUT@/cipher.bin" 0x20004000 16384
 echo "Q_DONE"
'''
magic=0x41455331
def analyze(a,b,image,cipher):
 w=struct.unpack('<45I',a)
 seq,entry,stage,done,flag=w[:5]
 x,y=w[16:29],w[32:45]
 start,end,t=x[3:6]
 checks=dict(dual=a==b,flash=image==page+b'\xff'*4,entry=entry in (0,0x80000,0x100000),stage=stage==4,done=done==140,flag=flag==magic,records=x[:10]==y[:10],sequence=x[:3]==(seq,entry,140),markers=x[12]==y[12]==magic,first_block=struct.pack('<4I',*x[6:10])==expected[:16],all_cipher=cipher==expected,interval=(end-start)&0xffffffff==t and t>0)
 return dict(raw=['%08x'%v for v in w],checks=checks,accepted=all(checks.values()),cipher_sha=sha(cipher),start=start,end=end,delta=t,cycles_per_byte=t/2293760 if all(checks.values()) else None)
def test():
 w=[0]*45
 w[:5]=[10,0,4,140,magic]
 for i in [16,32]:
  w[i:i+6]=[10,0,140,100,101,1]
  w[i+6:i+10]=struct.unpack('<4I',expected[:16])
  w[i+12]=magic
 a=struct.pack('<45I',*w)
 p=page+b'\xff'*4
 check(analyze(a,a,p,expected)['accepted'] and 'resume' not in cmd)
 for i in (0,1,2,3,4,16,19,21,22,28,32,44):
  b=bytearray(a);b[4*i]^=1
  check(not analyze(b,b,p,expected)['accepted'])
 for args in [(a,b,p,expected),(a,a,b'',expected),(a,a,p,expected[:-1])]:check(not analyze(*args)['accepted'])
 print('PASS synthetic mailbox and 15 negative checks, no board')
def gate():
 check(P('iss.log').read_text().count('matches=16384')==3)
 for n,size in [(1,32),(1,16384),(2,16384),(3,16384)]:
  f=f'r{n}_{size}'
  r=P(f+'.bin').read_bytes()
  check(len(r)==len(page) and sum(r[i:i+4]!=page[i:i+4] for i in range(0,len(r),4))==(1 if size==16384 else 2))
  logs=[P(f+core+'.log').read_text() for core in ('std','tag')]
  check(all('PASS cycles=' in log and 'FATAL' not in log for log in logs),f)
  check(logs[0].split('MB 0')[1].split('tb.sv')[0]==logs[1].split('MB 0')[1].split('tb.sv')[0])
 test()
if __name__!='__main__':sys.exit()
op=sys.argv[1]
if op=='test':test();sys.exit()
if op=='gate':gate();sys.exit()
lib=here.parent/'CY63300_内存安全首轮/sehtag_behavior_probe_20261201'
check(sha((lib/'run_board_v5_tcu_flow.py').read_bytes())=='2557fe845c61594e93c20bdab0b36dbcb2fd6c632dbd9476c8ab285a4b735956')
sys.path.insert(0,str(lib))
import run_board_v5_tcu_flow as ref
cold,debug=ref._load_board_scaffold()
import board
cold.ROOT=here/'board_runs'
hw=cold.board
check(hw.PAGE==512 and hw.EXPECTED.lower()=='08e4c87c985e56ce9beb09fd967dd7b4ad3b602dcd62f3a4a1002c64ddb4098a')
check(sha(board.TCL.read_bytes())=='55b0279b35911da1082885e615f007898ec764ee5d2503f1d5930c93d3bea560')
ref.require_probe_idle()
check(not debug())
multi=board.TCL.read_text('utf8').replace(' && $trigger != 0x600 && $trigger != 0x800','').replace('0x00000A00','0x00000600').replace('0x00000A8C','0x000005FC').replace('bytes=2700','bytes=1532')
check('if {$trigger != 0 && $trigger != 0x200 && $trigger != 0x400}' in multi)
if op in ('preflight','program'):
 cold.require_no_pending()
 check(not list(cold.ROOT.rglob('restore_pending.json')) and not list((here.parent/'VIII14').rglob('restore_pending.json')))
 gate()
if op=='preflight':
 check(not list(cold.ROOT.glob('*/program_started.json')))
 cold.preflight(page)
 sys.exit()
run,image,_,orig=cold.existing_run(cold.ROOT/sys.argv[2],page)
check(orig[512:1536]==b'\xff'*1024)
single=run/'restore512.tcl'
tcl=run/'three.tcl'
if op=='program':
 check(not list(cold.ROOT.glob('*/program_started.json')))
 tcl.write_text(multi,encoding='utf8')
 single.write_text(board.flash_tcl(512),encoding='utf8')
check(tcl.read_text('utf8')==multi and single.read_text('utf8')==board.flash_tcl(512))
journal=run/'restore_pending.json'
def snapshot(name):return hw.run_phase(run,tcl,image,name,'snapshot',65536)
def erase(folder,offset,data):
 check(offset in (0,512,1024) and len(data)==1536)
 j=next(j for j in range(offset,offset+512,4) if data[j:j+4]!=b'\xff'*4)
 result=hw.run_phase(folder,tcl,image,'erase_'+str(offset),'erase',1536,trigger=offset,sentinel=(j,int.from_bytes(data[j:j+4],'little')))
 check(result==data[:offset]+b'\xff'*512+data[offset+512:],'prefix differs')
 return result
def restore():
 check(journal.exists())
 cur=snapshot('before_restore_flash')
 check(cur[1536:]==orig[1536:])
 data=cur[:1536]
 for off in [1024,512]:
  if data[off:off+512]!=b'\xff'*512:data=erase(run,off,data)
 check(data[512:]==orig[512:1536])
 cold.recovery.RUN,cold.recovery.JOURNAL=run,journal
 cold.recovery.restore(orig,single)
if op=='program':
 cold.claim(run/'program_started.json',dict(image=sha(page),backup=sha(orig)))
 hw.run_ocd(run/'live','dump_image "@OUT@/prefix.bin" 0 1536\necho "Q_DONE"')
 check((run/'live/prefix.bin').read_bytes()==orig[:1536])
 cold.claim(journal,dict(image=sha(page),backup=sha(orig)))
 try:
  check(erase(run,0,orig[:1536])==b'\xff'*1536)
  check(image.read_bytes()==page)
  check(hw.run_phase(run,tcl,image,'programmed','program',1532,sentinel=(0,0xffffffff),program_bytes=1532)==page)
  full=snapshot('diagnostic_image')
  check(full==page+orig[len(page):])
  cold.claim(run/'program_verified.json',dict(full=sha(full)))
  print('PASS three pages, wait cold boot')
 except BaseException:
  restore()
  raise
elif op=='restore':restore()
elif op=='sample':
 check(journal.exists() and (run/'program_verified.json').exists())
 where=run/'cold'
 try:
  hw.run_ocd(where,cmd)
  res=analyze(*[(where/(n+'.bin')).read_bytes() for n in ['a','b','image','cipher']])
  print(res,flush=True)
  cold.claim(run/'measurement.json',res)
 finally:restore()
