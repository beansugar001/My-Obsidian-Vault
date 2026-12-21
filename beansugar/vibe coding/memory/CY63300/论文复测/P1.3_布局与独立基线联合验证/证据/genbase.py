from pathlib import Path as P
s=P('iv12.py').read_text()
s=s[:s.index('  for i,l in')]+'''  for l,n,pre,free in [('fresh8',8,0,0),('fresh128',128,0,0),('near253',3,253,0),('free8',8,0,1),('freeHigh',8,245,1)]:
   i=4
   t=P('bench.c')
   orig=(root/'engine/bench.c').read_text()
   fn=(root/'single.c').read_text().replace('PRECOUNT',str(pre)).replace('DOFREE',str(free))
   t.write_text(orig[:orig.index('static void bench_alloc_free_pair')]+fn+orig[orig.index('static void store_test'):])
'''+s[s.index('   print(l,flush=True)'):]
s=s.replace('i,1024,1000','i,n,0').replace("'D3 n=1024'","f'D3 n={n} '").replace('    log=l',"""    for f in P('.').glob(k+'.*'):shutil.copy2(f,l+f.suffix)
    log=l""")
P('single.py').write_text(s)

