from run import *
out=Path(sys.argv[1]).resolve()
for mode in sys.argv[2:]:
 f=out/mode;f.mkdir(exist_ok=True,parents=True)
 if mode=='cpu':
  simulate(f,[*sorted(core.glob('*.v')),D[3]/'cpu.sv'],'cpu')
 elif mode in ('h3only','h4only','pair34'):
  prepare(f)
  src=[h3 if mode!='h4only' else core/hat,core/handler if mode=='h3only' else h4]
  shutil.copy(out/'orig/ops.txt',f)
  simulate(f,[*src,core/system,D[5]/'guard.sv','bench.sv'],'tb_table_x_latency_sys')
 else:
  prefix=(hist/'tb/tb_table_x_suite.v').read_text().split('    initial begin')[0]
  put(f/'tb.sv',prefix+(D[7 if mode=='wrap' else 6]/('wrap.sv' if mode=='wrap' else 'native.sv')).read_text())
  simulate(f,[h3 if mode!='native0' else core/hat,'tb.sv'],'tb_table_x_suite')
