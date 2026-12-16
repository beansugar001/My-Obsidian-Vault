from pathlib import Path as P
import sys,os,subprocess as sp,zipfile,hashlib,platform,re,json,tempfile
os.chdir(P(__file__).resolve().parent)
def sha(b):return hashlib.sha256(b).hexdigest()
def sources():
 for f in sorted(P('src').glob('mb_*.c')):
  i=int(f.name.split('_')[1]);s=f.read_bytes()
  yield i,'base',s
  if i in (9,17,18):
   a,b={9:(b'QS_N 128u',b'QS_N 4096u'),17:(b'DIJ_N 32u',b'DIJ_N 64u'),18:(b'PAT_NUM_QUERIES 32u',b'PAT_NUM_QUERIES 50000u')}[i]
   if s.count(a)!=1:raise ValueError(f)
   t=s.replace(a,b)
   if i==17:t=t.replace(b'& 31u) == v',b'& 63u) == v').replace(b'128u, total_dist',b'256u, total_dist')
   yield i,'scale',t
def validate(rec,role):
 ids={'A':[9,10,17,18],'B':[11,12,15,16]}[role]
 assert rec['role']==role
 assert rec['headers']=={f.name:sha(f.read_bytes()) for f in P('src').glob('*.h')}
 expected={(i,k,o):sha(s) for i,k,s in sources() if i in ids for o in ('O1','O2','O3','Os')}
 seen={}
 for r in rec['rows']:
  i,k,o=r['id'],r['variant'],r['opt']
  assert expected.pop((i,k,o))==r['source'] and r['rc']==0
  m=re.fullmatch(r'BENCH id=(\d+) status=PASS checksum=(0x[0-9a-f]{8}) units=(\d+) aux0=(0x[0-9a-f]{8}) host_cyc=0',r['out'])
  assert m and int(m[1])==i and seen.setdefault((i,k),m.groups())==m.groups(),r
  if k=='scale':assert int(m[3])=={9:4096,17:256,18:50000}[i]
 assert not expected
 return seen
def execute(role):
 cc=os.environ.get('CC','gcc')
 rec=dict(role=role,compiler=sp.check_output([cc,'--version']).decode(errors='replace').splitlines()[0],os=platform.system(),arch=platform.machine(),headers={f.name:sha(f.read_bytes()) for f in P('src').glob('*.h')},rows=[])
 with tempfile.TemporaryDirectory(dir='.') as tmp:
  for i,k,s in sources():
   if i not in {'A':[9,10,17,18],'B':[11,12,15,16]}[role]:continue
   f=P(tmp)/'bench.c';f.write_bytes(s);exe=P(tmp)/'test.exe'
   for o in ['O1','O2','O3','Os']:
    flags=['-std=c99','-'+o,'-Wall','-Wextra','-Isrc']
    x=sp.run([cc,*flags,str(f),'-o',str(exe)],capture_output=True,timeout=90)
    y=sp.run([str(exe.resolve())],capture_output=True,timeout=60) if x.returncode==0 else x
    rec['rows'].append(dict(id=i,variant=k,opt=o,flags=flags,source=sha(s),rc=y.returncode,out=y.stdout.decode(errors='replace').strip(),messages=(x.stderr+y.stderr).decode(errors='replace')))
 path=P('../return_'+role+'_host.json')
 path.write_text(json.dumps(rec,indent=2),encoding='utf8')
 print(path,len(rec['rows']),'runs',len(validate(rec,role)),'variants verified')
if __name__=='__main__':
 if not __debug__:sys.exit('disable -O')
 if sys.argv[1]=='verify':
  for role in 'AB':print(role,validate(json.loads(P('../return_'+role+'_host.json').read_text(encoding='utf8')),role))
 else:execute(sys.argv[1])

