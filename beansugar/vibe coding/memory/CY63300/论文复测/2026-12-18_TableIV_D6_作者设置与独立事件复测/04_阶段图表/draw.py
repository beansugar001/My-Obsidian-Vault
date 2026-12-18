from PIL import Image,ImageFont,ImageDraw
import csv
from pathlib import Path
a=Path(__file__).parent
def data(f):return list(csv.DictReader((a/f).open(encoding='utf-8-sig')))
rows=data('table_IV_primary.csv')
old=data('historical_only.csv')
assert len(rows)==10 and len(old)==5
for history in (False,True):
 im=Image.new('RGB',(2373,1668 if not history else 1830),(205,221,193))
 d=ImageDraw.Draw(im)
 def put(x,y,t,h=84,left=False):
  f=ImageFont.truetype('C:/Windows/Fonts/times.ttf',h)
  b=f.getbbox(t)
  d.text((x if left else x-f.getlength(t)/2,y-(b[1]+b[3])/2),t,font=f,fill='black')
 put(1210,78,'TABLE IV',86)
 put(1210,174,'INSTRUCTION-LEVEL LATENCY UNDER DIFFERENT METADATA',70)
 put(1210,267,'CONDITIONS',70)
 for y in [402,612,1638]:d.line((93,y,2340,y),fill='black',width=5)
 put(93,457,'Operation / Scenario',84,True)
 xs=[1147,1486,1821,2168]
 keys=['BASE','SEHTAG','Extra','Sec. stalls']
 for x,k in zip(xs,keys):put(x,449,k);put(x,560,'(cyc/op)')
 for i,r in enumerate(rows):
  y=657+i*102.4
  mark=history and i in (4,9)
  put(93,y+5,r['Operation / Scenario']+(' *' if mark else ''),82,True)
  for x,k in zip(xs,keys):
   v=r[k]
   if mark and v=='未单测':
    subset=old[:1] if i==4 else old[1:]
    values={z['t5_cyc_per_op' if k=='SEHTAG' else 't6_sec_per_op'] for z in subset}
    assert len(values)==1
    v=values.pop()
   put(x,y,'—' if v=='未单测' else v if v=='N/A' else f'{float(v):.1f}')
 if history:
  put(93,1691,'D6 serial pilot, one round. Rows 1–4 use event windows. Rows 6–9 use C loops after empty-loop subtraction.',44,True)
  put(93,1760,'* Prior RTL runs only. These two rows were not remeasured in D6.',44,True)
 name='Table_IV_D6_history' if history else 'Table_IV_D6'
 im.save(a/(name+'.png'),dpi=(300,300))
 if not history:im.resize((760,534)).save(a/'preview.png')
