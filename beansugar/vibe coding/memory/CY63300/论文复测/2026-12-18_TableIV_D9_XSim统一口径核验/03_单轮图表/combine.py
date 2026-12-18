from pathlib import Path
exec((Path(__file__).resolve().parent/'draw_D9.py').read_text(encoding='utf-8-sig'))
for i,j in [(1,1),(2,2),(4,5)]:
 rows[i][2]=ev[j][2];rows[i][4]=ev[j][3]
for col in [2,4]:rows[3][col]=' / '.join(ev[j][col if col==2 else 3] for j in (3,4))
for i in range(1,5):rows[i][0]+=' *'
rows[3][0]+=' (C / S)'
for i in [8,9]:rows[i][0]+=' (LW / SW)'
render('Table_IV_D9_combined',rows,['*  Hardware service, request through finish. Stalls end at selection or match. C / S = contiguous / scattered.','Other values: net C cycles and CSR stalls per iteration. LW / SW = load / store. D9 W8, XSim 2022.2, one round.'],[950,540,540,540,540],['(cyc/op)']*4)
p=out/'Table_IV_D9_combined.png'
im=Image.open(p);pic=Image.new('RGB',(im.width,im.height+66),'#cdddc1');pic.paste(im)
ImageDraw.Draw(pic).text((72,im.height-15),'Free-pool n = 9, normal free n = 8, other measured cases n = 100,000.   —  No separate result.   N/A  Not applicable.',font=ImageFont.truetype('C:/Windows/Fonts/times.ttf',44),fill='black',anchor='lm')
pic.save(p,dpi=(300,300));pic.thumbnail((1000,700));pic.save(out/'combined_preview.png')
