import sys,struct,json,hashlib,os,zlib
from pathlib import Path as P
sys.dont_write_bytecode=True
here=P(__file__).resolve().parent
os.chdir(here)
def check(v):
 if not v:raise ValueError('verification failed')
page=P('candidate_page.bin').read_bytes()
sha=lambda x:hashlib.sha256(x).hexdigest()
check(len(page)==512 and sha(page)=='39e9371a005e71438316acdb9936fc525b49a315e7643e6c4b21ad994fdbd0c5')
cmd='''
 dump_image "@OUT@/mailbox_a.bin" 0x2000F000 36
 dump_image "@OUT@/mailbox_b.bin" 0x2000F000 36
 dump_image "@OUT@/startup_page.bin" 0 512
 echo "Q_DONE"
'''
def parse(a,b,p):
 check(a==b and p==page)
 magic,entry,n,k,done,crc,start,end,t=struct.unpack('<9I',a)
 check(magic==0x43524331 and entry in (0,0x80000,0x100000) and n==32768 and k==done==250 and crc==0xa45cbd14 and t==((end-start)&0xffffffff) and t>0)
 return dict(entry=hex(entry),bytes_per_block=n,rounds=k,crc=hex(crc),start=start,end=end,cycles=t,cycles_per_byte=t/(n*k),MB_s_nominal=16*n*k/t)
action=sys.argv[1]
if action=='test':
 a=struct.pack('<9I',0x43524331,0,32768,250,250,0xa45cbd14,1,65536001,65536000)
 check(parse(a,a,page)['MB_s_nominal']==2 and 'resume' not in cmd)
 for args in [(a,b'',page),(a,a,b''),(bytes(36),bytes(36),page)]:
  try:parse(*args)
  except ValueError:continue
  raise RuntimeError()
 print('Synthetic decoder/dual read/page/invalid/no resume PASS. No device.')
 sys.exit()
lib=here.parent/'CY63300_内存安全首轮/sehtag_behavior_probe_20261201'
check(sha((lib/'run_board_v5_tcu_flow.py').read_bytes())=='2557fe845c61594e93c20bdab0b36dbcb2fd6c632dbd9476c8ab285a4b735956')
sys.path.insert(0,str(lib))
import run_board_v5_tcu_flow as ref
cold,debug=ref._load_board_scaffold()
cold.ROOT=here/'board_runs'
check(cold.board.PAGE==512 and cold.board.EXPECTED.lower()=='08e4c87c985e56ce9beb09fd967dd7b4ad3b602dcd62f3a4a1002c64ddb4098a')
ref.require_probe_idle()
check(not debug())
if action in ['preflight','program']:
 check(not list(cold.ROOT.rglob('restore_pending.json')))
 d=json.loads(P('rtl.json').read_text())
 check(d['sha']==sha(page) and d['crc']==0xa45cbd14==zlib.crc32(P('block.bin').read_bytes()*250) and d['mb'][0]==d['mb'][1])
 check(P('iss.log').read_text().count('crc=a45cbd14')==3)
if action=='preflight':
 cold.preflight(page)
 sys.exit()
run,image,tcl,original=cold.existing_run(cold.ROOT/sys.argv[2],page)
def restore():
 cold.restore(run,tcl,original,image)
 print('Restoration returned')
if action=='program':
 try:cold.program(run,image,tcl,original,page)
 except BaseException:
  if (run/'restore_pending.json').exists():restore()
  raise
elif action=='restore':restore()
elif action=='sample':
 check((run/'program_verified.json').exists() and (run/'restore_pending.json').exists())
 where=run/'cold'
 try:
  cold.board.run_ocd(where,cmd)
  result=parse(*[(where/(n+'.bin')).read_bytes() for n in ['mailbox_a','mailbox_b','startup_page']])
  print(result,flush=True)
  (run/'measurement.json').write_text(json.dumps(result,indent=2))
 finally:restore()
