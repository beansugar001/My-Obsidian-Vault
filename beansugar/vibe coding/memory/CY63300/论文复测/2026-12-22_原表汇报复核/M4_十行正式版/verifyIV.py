from pathlib import Path
import csv,sys,docx,hashlib,re,json
from decimal import Decimal,ROUND_HALF_UP
w=Path('D:/CY_SIM/P15M/05_m4_table4')
def readcsv(p):return list(csv.DictReader(p.read_text(encoding='utf-8-sig').splitlines()))
a=readcsv(w/'m4_table4_unified.csv')
b=readcsv(Path('表IV主表复算.csv'))
print(a[0].keys())
d=docx.Document(Path(sys.argv[1]) if len(sys.argv)>1 else Path('复测汇报.docx'))
assert len(a)==len(b)==10 and len(d.tables[1].rows)==11
assert 'P1.5M' in ' '.join(p.text for p in d.paragraphs[:20])
checked=red=na=0
for i,(r,u) in enumerate(zip(a,b),1):
 t=d.tables[1].rows[i]
 for j,(key,own,col) in enumerate([('base','BASE','base'),('sehtag','SEHTAG','sehtag'),('extra','Extra','extra'),('stall_first_ex','Sec.stalls估计','stall')],1):
  cell=t.cells[j]; txt=cell.text
  val=r['ours_'+key]
  if not val:
   assert not u[own] and txt=='N/A',(i,key,txt)
   na+=1
   continue
  v=Decimal(u[own]);paper=Decimal(r['paper_'+col]);expected=Decimal(val)
  assert abs(expected-v)<=Decimal('0.00005001'),(i,v,expected)
  pp,vs=txt.replace('−','-').split(' → ')
  got,pct=vs.split('（')
  assert Decimal(pp)==paper and abs(Decimal(got)-v)<=Decimal('0.00050001'),(i,got,v)
  err=(v-paper)/paper*100
  assert abs(err-Decimal(pct.strip('）%')))<=Decimal('0.005001'),(i,err,pct)
  isred=str(cell.paragraphs[0].runs[-1].font.color.rgb)=='C00000'
  assert isred==(abs(err)>5),(i,err,isred)
  checked+=1;red+=isred
 print(i, t.cells[1].text,t.cells[2].text,t.cells[3].text,t.cells[4].text)
print('Cells verified',checked,'NA',na,'red',red)
assert (checked,na)==(32,8)
assert '待完成' not in str([c.text for row in d.tables[1].rows for c in row.cells])
print('Extra tables: ',[(i, t.rows[0].cells[0].text) for i,t in enumerate(d.tables) if '14.00988' in t._tbl.xml or '2.96435' in t._tbl.xml or '26.35 MHz' in t._tbl.xml])

