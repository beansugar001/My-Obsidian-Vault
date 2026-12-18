from pathlib import Path
original=Path(__file__).with_name('draw_D9.py').read_text(encoding='utf-8-sig')
original=original.replace("save('audit.csv',","if False:save('audit.csv',").replace("render('Table_IV_D9',","if False:render('Table_IV_D9',")
original=original.replace('.5f','.2f')
exec(original.split("render('D9_events'")[0])
from fractions import Fraction as F
def diag(s,kind):
 b=D['BASE',s];w=D['W8',s]
 assert b['bn']==b['fn']==100000
 if kind in ['first','free']:
  line=next(x for x in (src/'audit9/BASE/pair.log').read_text().splitlines() if x.startswith('FIFO8 '))
  if kind=='first':
   assert w['first5']==9
   base=F(int(re.search(r'ba9=(\d+)',line)[1]),9);prot=F(w['firstsvc5'],9)
  else:
   assert w['norm6']==8
   base=F(int(re.search(r'bf8=(\d+)',line)[1]),8);prot=F(w['normsvc'],8)
 else:
  base=F(b['ba'],b['bn']);prot=F(w['done5'],w['req5'])
 return [f'{float(x):.2f}' for x in (base,prot,prot-base)]
for i,j,s,k in [(1,1,'pair','first'),(2,2,'warmPair','all'),(4,5,'pair','free')]:
 rows[i][1:]=diag(s,k)+[ev[j][3]]
rows[3][1:]=[' / '.join(x) for x in zip(diag('near245','all')+[ev[3][3]],diag('scatter','all')+[ev[4][3]])]
for i in range(1,5):rows[i][0]+=' *'
rows[3][0]+=' (C / S)'
for i in [8,9]:rows[i][0]+=' (LW / SW)'
save('Table_IV_D9_2dp.csv',rows)
name='Table_IV_D9_2dp'
render(name,rows,['*  BASE measures the software free-list head read through update. SEHTAG measures hardware request through completion.','    Extra is their diagnostic difference only. Sec. stalls run from request to resource selection or release match.'],[960,580,580,580,580],['(cyc/op)']*4)
p=out/(name+'.png')
im=Image.open(p);pic=Image.new('RGB',(im.width,im.height+195),'#cdddc1');pic.paste(im)
for i,t in enumerate(['Rows 6–9 use net C cycles and CSR stalls per iteration. C / S = contiguous / scattered. LW / SW = load / store.','Free-pool n = 9, normal free n = 8, other measured cases n = 100,000 each. D9 W8, Vivado XSim 2022.2, one round.','—  Not run in D9.     N/A  Not applicable.']):
 ImageDraw.Draw(pic).text((72,im.height-15+65*i),t,font=ImageFont.truetype('C:/Windows/Fonts/times.ttf',44),fill='black',anchor='lm')
pic.save(p,dpi=(300,300));pic.thumbnail((1120,780));pic.save(out/(name+'_preview.png'))

