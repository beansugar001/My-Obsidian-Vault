from run import *
# Independent instruction and data ports, retaining the same combinational SRAM.
src=P('short.sv').read_text().replace("req ? 32'h1 : rom","rom").replace('.rib_hold_flag_i(req)',".rib_hold_flag_i(1'b0)")
P('ports.sv').write_text(src)
for name in ['std','tag']:
 command=P(name+'.build').read_text(encoding='utf8',errors='replace').splitlines()[0].split()
 command=[('ports'+name+'.vvp') if x==name+'.vvp' else 'ports.sv' if x=='tb.sv' else x for x in command]
 run('ports'+name+'.build',*command)
 for size in [16,128]:
  base=f'r1_{size}'
  log=run(base+name+'_ports.log','vvp','ports'+name+'.vvp','+park=448','+base='+base,'+n=1','+words='+str(size//4))
  assert 'PASS ' in log
  print(base,name,log.split('PASS ')[1].splitlines()[0],flush=True)
