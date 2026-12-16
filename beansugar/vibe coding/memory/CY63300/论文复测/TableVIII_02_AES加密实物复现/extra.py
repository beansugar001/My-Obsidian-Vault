from run import *
# The generator initializes two test blocks even when only one is timed.
P('short.sv').write_text(P('tb.sv').read_text().replace('addr<32\'h20004000+words*4','addr<32\'h20004000+(words<8?8:words)*4'))
for name in ['std','tag']:
 command=P(name+'.build').read_text(encoding='utf8',errors='replace').splitlines()[0].split()
 command=[('short'+name+'.vvp') if x==name+'.vvp' else 'short.sv' if x=='tb.sv' else x for x in command]
 run('short'+name+'.build',*command)
for size in [16,128]:
 base,park=build(1,size)
 for name in ['std','tag']:
  log=run(base+name+'.log','vvp','short'+name+'.vvp','+park=%x'%park,'+base='+base,'+n=1','+words='+str(size//4))
  assert 'PASS ' in log
  print(base,name,log.split('PASS ')[1].splitlines()[0],flush=True)
