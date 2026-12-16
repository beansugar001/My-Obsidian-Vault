from pathlib import Path as P
import os,shutil,sys,subprocess,json
os.chdir(P(__file__).resolve().parent)
for n in (2,3):
 d=P('rtl2' if n==2 else 'rtl3long')
 d.mkdir(exist_ok=True)
 if (d/'rtl.json').exists():continue
 shutil.copy('crc.S',d)
 (d/'tb.sv').write_text(P('tb.sv').read_text().replace('t>800000','t>1200000'))
 src=P('build.py').read_text(encoding='utf8').replace('[250,1]','[250,%d]'%n).replace('32768,1,1,zlib.crc32(data)','32768,%d,%d,zlib.crc32(data*%d)'%(n,n,n))
 (d/'build.py').write_text(src,encoding='utf8')
 subprocess.run([sys.executable,d/'build.py'],check=True)
 assert (d/'candidate_page.bin').read_bytes()==P('candidate_page.bin').read_bytes()
 assert (d/'firmware.hex').read_text()!=P('firmware.hex').read_text()

