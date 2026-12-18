from pathlib import Path as P
import zipfile,os,sys,subprocess as sp,shutil
for k in sys.argv[1:]:
 t=P('deliveryD1')/k
 a=P((t/'path.txt').read_text())
 env=dict(os.environ,CY_BATCH='1',PATH=(r'D:\Xilinx\Vivado\2022.2\bin;' if k in ('TV','TVI') else r'D:\project\tools\iverilog-msys2-v12\ucrt64\bin;D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin;')+os.environ['PATH'])
 def run(cmd,success):
  with (t/'accept.log').open('a') as f:
   c=sp.call(['cmd','/c',cmd+'.cmd'],env=env,cwd=a,stdout=f,stderr=sp.STDOUT)
   print(cmd,c,file=f)
   assert (c==0)==success
 run('01_START',True)
 if k=='TVI':run('02_RUN',False)
 run('03_RECOVER',True)
 for p in (a/'RETURN').glob('*.zip'):
  with zipfile.ZipFile(p) as z:
   assert not z.testzip() and 'delivery.txt' in z.namelist()
   if '_smoke_DONE_' in p.name:
    assert z.read('status.txt').startswith(b'smoke completed') and 'precheck/status.txt' in z.namelist()
    shutil.copy(p,t)
   if '_FAILED_' in p.name:shutil.copy(p,t)
 assert list(t.glob('*smoke_DONE*.zip')) and list((a/'RETURN').glob('*smoke_*_DONE*.zip'))
 (t/'pass.txt').write_text('PASS')

