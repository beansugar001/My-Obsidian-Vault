from run import *
out=Path(sys.argv[1]).resolve()
names='n op idx ok ex ec lat address qc head tail bitmap recent'.split()+[k for k in fields[27:] if not k.startswith('ram')]
prefix=(hist/'tb/tb_table_x_suite.v').read_text().split('    initial begin')[0]
for h,l in [(core/hat,'mix0'),(h3,'mix3')]:
 f=out/l;f.mkdir(exist_ok=True)
 put(f/'tb.sv',prefix+(D[7]/'mixed.sv').read_text())
 def play(folder,ops):
  folder.mkdir(exist_ok=True)
  put(folder/'ops.txt','\n'.join(ops)+'\n')
  simulate(folder,[h,f/'tb.sv'],'tb_table_x_suite')
  rows=[dict(zip(names,map(int,s.split(',')[1:]))) for s in (folder/'raw.log').read_text().splitlines() if s.startswith('M,')]
  assert len(rows)==len(ops)
  return rows
 seq=generate('stress')
 rows=play(f,[t[0] for t in seq])
 assert (f/'ops.txt').read_bytes()==(out/'stress/ops.txt').read_bytes()
 metrics={};first={};allrows=[]
 for j,((op,g,stage,exp),o) in enumerate(zip(seq,rows)):
  if stage not in ('mix','long'):continue
  m=metrics.setdefault(g,dict(count=0,metadata=0,response=0,timeout=0,stale_without_input=0,other_response=0))
  m['count']+=1
  d=check(o,{k:exp[k] for k in names[8:]})
  wrong=o['ec']!=exp['ec'] or o['ex']!=exp['ex'] or o['ok']!=1-exp['ex'] or (o['op']==1 and o['address']!=exp['ret'])
  m['metadata']+=int(bool(d));m['response']+=int(wrong);m['timeout']+=int(o['lat']>=400)
  if wrong:m['stale_without_input' if exp['ec']==12 else 'other_response']+=1
  allrows.append([j+1,g,stage,exp['ec'],o['ec'],o['lat'],int(wrong),len(d)])
  if (wrong or d) and g not in first:
   first[g]=dict(n=j+1,diff=d,expected=exp['ec'],actual=o['ec'])
   start=max(z for z in range(j+1) if seq[z][3]['op']==0)
   put(f/('prefix'+g+'.txt'),'\n'.join(t[0] for t in seq[start:j+1]))
 with (f/'result.csv').open('w',newline='') as csvfile:
  w=csv.writer(csvfile);w.writerow('n group stage expected actual latency wrong_response metadata_diffs'.split());w.writerows(allrows)
 js(f/'first.json',first);js(f/'metrics.json',metrics)
 print(l,{k:sum(m[k] for m in metrics.values()) for k in metrics['17']})
 if l=='mix0':
  mini=play(f/'minimal',['0 0 0 16 0','1 0 0 16 0','2 0 0 16 0'])
  assert mini[-1]['qc']==1 and mini[-1]['bitmap']==0
 else:
  mini=play(f/'minimal',['0 0 0 16 0']+[f'1 {i} 0 16 0' for i in range(9)]+[f'2 {i} 0 16 0' for i in range(9)]+['1 0 0 16 0','3 0 1 16 0'])
  assert mini[-1]['ok']==1 and mini[-1]['gen0']==2

