from pathlib import Path as P
import subprocess as sp,tempfile,zipfile,time
d=P(tempfile.mkdtemp(prefix='interactive3'))/'TIV_D5'
with zipfile.ZipFile('TIV_D5_release.zip') as f:f.extractall(d.parent)
P('where_step5').write_text(str(d))
with (d/'interactive.log').open('wb') as log:
 p=sp.Popen([r'D:\Xilinx\Vivado\2022.2\tps\win64\git-1.9.5\bin\tclsh.exe','docs/full.tcl'],cwd=d,stdin=sp.PIPE,stdout=log,stderr=sp.STDOUT)
 p.stdin.write(b'STEP\n');p.stdin.flush()
 while p.poll() is None:
  time.sleep(2)
  if b'Enter RUN' in (d/'interactive.log').read_bytes():
   p.stdin.write(b'PAUSE\n');p.stdin.flush();break
 p.wait()
s=(d/'interactive.log').read_text()
assert 'operator paused; use RESUME' in s and 'EOFError' not in s
print('STEP PASS')



