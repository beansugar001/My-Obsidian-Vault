from pathlib import Path as P
import csv,re
out=P(__file__).resolve().parent
src=out if (out/'D9_2dp.py').exists() else out.parent/'03_单轮图表'
data=[]
for s,code in [('df',8),('bounds_read',10),('bounds_write',10),('uaf_read',9),('uaf_write',9)]:
 t=(out/'fault9'/'r1'/s/'sim.log').read_text(errors='replace')
 q={k:int(v) for k,v in re.findall(r'(\w+)=\s*(\d+)',next(x for x in t.splitlines() if x.startswith('VERIFIED')))}
 assert q['flags']==101000 and q['code']==code and q['N']==100000 and '$finish called' in t and q['whole']==q['wait']+q['response']
 data.append([s,code]+[q[k]/q['N'] for k in ['wait','response','whole','csr','held']])
with (out/'faults.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow('scene code request_to_detection detection_to_handler request_to_handler CSR freeze'.split());w.writerows(data)
assert len(set(tuple(x[2:]) for x in data[1:]))==1
code=(src/'D9_2dp.py').read_text(encoding='utf-8-sig').replace("Path(__file__).with_name('draw_D9.py')","src/'draw_D9.py'").replace("src/'draw_D9.py'.read_text","(src/'draw_D9.py').read_text").replace('Table_IV_D9_2dp','Table_IV_D9_supplement')
i=code.index("save('Table_IV_D9_supplement")
code=code[:i]+"""rows[5]=['hfree / double-free †','N/A',format(data[0][2]+1,'.2f'),'N/A',format(data[0][5],'.2f')]
rows[10]=['Bounds/UAF detection †','N/A',format(data[1][3],'.2f'),'N/A',format(data[1][5],'.2f')]
"""+code[i:]
code=code.replace('—  Not run in D9.     N/A  Not applicable.','†  Trap-enabled W8. Double-free: request through error (inclusive). Bounds/UAF: detection to handler. Stalls: CSR delta / N.')
exec(code)
