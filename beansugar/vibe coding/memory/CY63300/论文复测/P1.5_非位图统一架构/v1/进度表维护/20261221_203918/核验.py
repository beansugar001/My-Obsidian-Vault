from pathlib import Path as P
import re,ast,csv,hashlib
t=P("CY63300_SEHTAG_论文复测进度表.md")
b=P(__file__).resolve().parent
v=b.parents[1]
raw=t.read_bytes()
orig=(b/'更新前.md.bak').read_bytes()
tail=orig.split(b'\n',1)[1]
assert raw.endswith(tail)
head=raw[:-len(tail)].decode('utf8')
head=re.sub(r'\[([^\]]+)\]\(#([^\)]+)\)',r'[[#\2|\1]]',head)
head=head.replace('[[#下一轮验收条件|下一步]]','[[#版本与取数依据|版本索引]] · [[#下一轮验收条件|下一步]]')
head=head.replace('[[#版本与取数依据|版本索引]] · [[#版本与取数依据|版本索引]]','[[#版本与取数依据|版本索引]]')
head=head.replace('本轮新增的 42 组实验','P1.5i 的 42 组实验').replace('当前 IV 对照来源','当前表 IV 对照来源').replace('首次事件¹','首次事件¹').replace('表 IV 仍在复测','表 IV 仍在复测')
head=re.sub(r'\n{3,}','\n\n',head)
links=re.findall(r'\]\(([^)]+)\)',head)
for p in links:assert P(p).is_file(),p
anchors=re.findall(r'\[\[#([^|]+)\|',head)
assert len(anchors)==7 and all(head.count('## '+h+'\n')==1 for h in anchors)
def get(a,f):
 d=v/('P1.5'+a);x=d/(f+'.csv')
 assert hashlib.sha256(x.read_bytes()).hexdigest() in (d/'SHA256.txt').read_text(encoding='utf-8-sig').lower()
 return list(csv.DictReader(x.open(encoding='utf-8-sig')))
def table(h):
 block=head.split('|'+h+'|',1)[1].split('\n\n')[0]
 return [l.split('|')[1:-1] for l in block.splitlines()[2:]]
iv=table('场景')[0:10];h=get('h','compare')
assert len(iv)==10
for j,r in enumerate(h[:10]):
 row=iv[j]
 assert float(row[2])==float(r['paper'])
 for c,k in [(5,'BASE'),(6,'SEHTAG'),(7,'Extra')]:
  if not r[k]:assert row[c]=='—';continue
  x=float(r[k]);p=float(row[c-4]);assert row[c]==f'{x:g}（{x/p-1:+.2%}）'
 if r['BASE']:assert float(r['SEHTAG'])-float(r['BASE'])==float(r['Extra'])
 assert row[8]==r['EX_to_first_or_detect']
for r in (h[10],h[-1]):assert r['samples']=='100000' and r['BASE']=='6'
i=get('i','results');hist=get('i','hist');tab=table('策略')
assert len(i)==42 and len(tab)==7
for n,r in enumerate(i):
 for k in ['alloc','release','tail']:
  z=next(z for z in hist if (z['arch'],z['mode'],z['metric'])==(r['arch'],r['mode'],k))
  m=ast.literal_eval(z['distribution']);cnt=sum(m.values())
  assert cnt==(3 if k=='tail' else 6144) and sum(u*w for u,w in m.items())/cnt==float(r[k])
 assert tab[n//6][2+n%6]==f"{float(r['alloc']):.3f} / {float(r['release']):.3f}"
 assert tab[n//6][1]==r['tail']
f=get('f','stats')
for row in table('阶段'):
 for j,a in enumerate('ABC'):
  r=next(r for r in f if r['arch']==a and r['loops']=='100000' and r['stage']==row[0])
  assert row[1]==r['samples'] and row[j+3]==' / '.join(r[k] for k in ['EX_or_gap_avg','P99','max'])
e=get('e','points')
for row in table('容量'):
 for j,a in enumerate('ABC'):
  z=[x for x in e if x['arch']==a and x['cap']==row[0] and x['queue']=='0' and x['mode']=='up']
  assert len(z)==4 and row[j+2]==' / '.join(x['snapshot'] for x in z)
  assert row[1]==' / '.join(x['ref'] for x in z)
  if a=='B':assert row[5]==' / '.join(x['EX'] for x in z)
assert t.read_bytes()==raw
out=head.encode()+tail
if out!=raw:
 (b/'跳转修订前.md.bak').write_bytes(raw)
 tmp=b/'check.tmp';tmp.write_bytes(out);tmp.replace(t)
assert t.read_bytes()==out
s=f'首页通过核验。{len(anchors)} 个标题锚点，{len(links)} 处文件链接，表 IV 十行及两个近满全量样本数，42 组共 126 份分布复算，表 X 三阶段三版，表 XII 四容量三版。旧正文逐字节一致。未检查历史区旧链接。'
(b/'首页核验.txt').write_text(s,encoding='utf8')
print(s)
