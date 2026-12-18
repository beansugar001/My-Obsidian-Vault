from pathlib import Path as P
import sys,os,tempfile,zipfile,hashlib,csv,shutil
root=P.cwd()
m=sys.argv[1]
a=P(tempfile.mkdtemp())/'TIV_D5'
with zipfile.ZipFile('TIV_D5_release.zip') as z:z.extractall(a.parent)
b=P(P('d5_'+m).read_text())
def sha256(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for p in (a/'engine').rglob('*'):
 if p.is_file() and p.name not in ('dispatch.py','wave.tcl'):assert sha256(p)==sha256(b/p.relative_to(a))
for p in (a/'ROM_100k').glob('*.hex'):assert sha256(p)==sha256(b/p.relative_to(a))
sys.path.insert(0,str(a/'engine'))
sys.argv=['dispatch.py','audit',m]
src=(a/'engine/dispatch.py').read_text(encoding='utf8')
g={'__file__':str(a/'engine/dispatch.py')}
exec(src.split('try:main()')[0],g)
work=g['work']; sub=work/'audit'
z0=b/'results'/m/'AUDIT'/'audit'
entries=[]
for row in csv.DictReader((a/'manifest.csv').open()):
 mode=row['mode'];kind=row['kind'];name=row['scenario']
 i=next(k for k,v in g['cases'].items() if v==name)
 key=row['hex'][:-4];log=key+'_01.log'
 q=g['parse'](z0/mode/log,mode,i,37,12,kind)
 (sub/mode).mkdir(parents=True,exist_ok=True)
 for suffix in [log,key+'.hex',key+'.c',key+'.dis','commands.txt']:
  shutil.copy(z0/mode/suffix,sub/mode)
 entries.append(dict(kind=kind,stage='audit',mode=mode,scenario=name,trial=1,warmup=0 if i==4 else 12*(9 if i in (1,3,7) else 1),unit='cyc/pair' if i in (4,8,9) else 'cyc/iteration',cost=q['net']/37,security=q['stalls']/37 if mode!='BASE' else 'NA',rom=sha256(sub/mode/(key+'.hex')),log=mode+'/'+log,**q))
assert len(entries)==72
g['save'](sub/'rounds.csv',entries)
g.update(root=sub,entries=entries,n=37,R=1)
exec('if True:\n paired=[];rows=[]'+src.split(' paired=[];rows=[]')[1].split('def main():')[0],g)
g['pack']('REPARSED_AUDIT_ONLY')
out=root/('replay_'+m);out.mkdir(exist_ok=True)
for p in sub.glob('*.csv'):shutil.copy(p,out)
shutil.copy(next((a/'RETURN').glob('*.zip')),out)
print('REPLAY PASS',len(entries))

