from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
import csv
a=Path(__file__).parent
S=2
for scope in ['C','solo','matched']:
 rows=[r for r in csv.DictReader((a/'table_IV.csv').open(encoding='utf-8-sig')) if r['scope']==scope]
 main=[r for r in csv.DictReader((a/'table_IV.csv').open(encoding='utf-8-sig')) if r['scope']=='C']
 im=Image.new('RGB',(1280*S,1040*S),(207,222,195));d=ImageDraw.Draw(im)
 def write(x,y,s,h=44,anchor='mm',font='times.ttf'):
  f=ImageFont.truetype('C:/Windows/Fonts/'+font,h*S)
  d.text((x*S,y*S),s,font=f,anchor=anchor,fill='#0d130e')
 write(640,42,'TABLE IV',45)
 write(640,96,'INSTRUCTION-LEVEL LATENCY UNDER DIFFERENT METADATA',37)
 write(640,146,'CONDITIONS',37)
 for y in [216,330,883]:d.line((50*S,y*S,1262*S,y*S),fill='#0d130e',width=5)
 write(50,243,'Operation / Scenario',44,'lm')
 xs=[618,800,981,1170]
 for x,title in zip(xs,['BASE','SEHTAG','Extra','Sec. stalls']):
  write(x,243,title);write(x,298,'(cyc/op)')
 for i,r in enumerate(rows):
  vals=[r[k] for k in ['BASE','SEHTAG','Extra','Sec. stalls']]
  if i<4:vals=['—',main[i]['service_cycles'],'—',main[i]['event_wait']]
  write(50,355+i*55,r['Operation / Scenario'],43,'lm')
  for x,v in zip(xs,vals):
   try:v=f'{float(v):.1f}'
   except ValueError:v='—' if v=='未单测' else v
   write(x,355+i*55,v)
 name={'C':'C loop, empty-loop corrected','solo':'Streamlined loop','matched':'Matched-control difference'}[scope]
 for j,line in enumerate(['D5   /   Serial search    •    Pilot, 1 round    •    37 iterations per case, 9 first-use allocations',
 'Rows 1–4: hardware service and event wait.   Rows 6–9: '+name+'.',
 '—  Not measured separately or unavailable.     N/A  Not applicable.     Load and store weighted equally.']):
  write(50,916+42*j,line,25,'lm')
 im.save(a/f'Table_IV_D5_{scope}.png')
 if scope=='C':im.resize((800,650)).save(a/'preview.png')

