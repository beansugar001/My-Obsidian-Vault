from pathlib import Path as P
import zipfile,hashlib,sys
r=P('HW12build/TV12');e=r/'engine'
def edit(p,changes):
 s=p.read_text(encoding='utf8')
 for a,b in changes:s=s.replace(a,b)
 p.write_bytes(s.encode())
edit(r/'00_先读我.txt',[('HW11.1','HW12'),('14','11'),('HAT 压缩是否有效，删掉四个模块能省多少','同步 HAT 和保留全部字段的影子表能否减少核心资源'),('Vivado 2022.2 和','Vivado 2025.1（或 2022.2，整轮一致）和'),('2022.2/','2025.1/'),('2022.2\\','2025.1\\'),('Icarus Verilog 12','Icarus Verilog 12'),('完整解压','不要复用旧版目录。完整解压')])
edit(r/'04_零基础手动Vivado仿真.md',[('2022.2','2025.1 或 2022.2'),('TV11','TV12'),('compact 或 cut','shadow、bram 或 both')])
m=e/'SHA256.txt'
h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
m.write_bytes(''.join(h(p)+'  '+p.relative_to(r).as_posix()+'\n' for p in sorted(r.rglob('*')) if p.is_file() and p!=m).encode())
with zipfile.ZipFile('TV12.zip','w',8) as t:
 for p in r.rglob('*'):
  if p.is_file():t.write(p,p.relative_to(r.parent))
with zipfile.ZipFile('TV12.zip') as t:
 assert not t.testzip()
 t.extractall(sys.argv[1])
print(h(P('TV12.zip')))

