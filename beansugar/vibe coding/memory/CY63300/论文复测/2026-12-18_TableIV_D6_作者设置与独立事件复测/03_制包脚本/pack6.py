from pathlib import Path as P
import json,zipfile,hashlib
a=P('TIV_D6')
def files():return [p for p in a.rglob('*') if p.is_file() and '__pycache__' not in p.parts]
(a/'seal.json').write_text(json.dumps({p.relative_to(a).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files() if p.name!='seal.json'}))
with zipfile.ZipFile('TIV_D6.zip','w',8) as z:
 for p in files():z.write(p,p)

