import zipfile,json,csv,hashlib
z=zipfile.ZipFile(r'D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\P1.5_非位图统一架构\v1\P1.5N\19_R14三机实验规划\04_正式回传\R14B\20261225_164839_662180\RETURN_R14B_FULL_DONE_20261225_164839_662180.zip')
o=zipfile.ZipFile(r'D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\P1.5_非位图统一架构\v1\P1.5N\19_R14三机实验规划\01_下发任务包\R14B_Unified.zip')
def read(f,a=z):return a.read(a.namelist()[0].split('/')[0]+'/'+f)
def get(f):return read(f).decode('utf-8-sig')
import tempfile,subprocess,sys,re
with tempfile.TemporaryDirectory() as d:
 o.extractall(d)
 a=subprocess.run([sys.executable,'-B',d+'/R14B/review.py',z.filename],capture_output=True)
 print(a.stdout.decode(errors='replace'),a.stderr.decode(errors='replace'))
 a.check_returncode()
for t in json.loads(get('tasks.json')):
 if 'formal' not in t:continue
 k=t['id']; path='work/formal/runs/'+k+'/'; h=t['formal']['img']+'.hex'
 assert read(path+h)==read('engine/table08/images/'+h,o)
 assert all('-d '+v+'=1' in get(path+'x.f') for v in ['BASE_MODE','R6_POP','R13_IDX4'])
 assert '$finish' in get(path+'xsim.log')
 print(k,'image+flags+finish OK')
for k in ['BASE','BF','IDX','DUAL']:
 path='work/synthesis/'+k+'/'
 u=get(path+'util.rpt')
 print(k,re.findall(r'Slice (?:LUTs\*|Registers)\s*\|\s*(\d+)',u),re.search(r'Setup :.*',get(path+'estimated_timing.rpt')).group())
print('ZIP SHA256',hashlib.sha256(open(z.filename,'rb').read()).hexdigest())
