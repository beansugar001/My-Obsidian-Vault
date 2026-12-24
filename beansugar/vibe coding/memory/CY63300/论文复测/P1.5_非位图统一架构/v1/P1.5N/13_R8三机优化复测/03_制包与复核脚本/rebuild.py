"""Rebuild the supplied RV32IM sources in a temporary directory and compare bytes."""
import json,os,shutil,struct,subprocess,sys,tempfile
from pathlib import Path

def compile_one(folder, spec, target):
    prefix=os.environ.get('RISCV_PREFIX','riscv-none-embed-')
    flags=spec['flags']
    env=dict(os.environ,TMP=str(target),TEMP=str(target),TMPDIR=str(target))
    def run(tool,*args):
        return subprocess.check_output([prefix+tool,*args],cwd=folder,env=env)
    elf=target/'program.elf'
    raw=target/'program.bin'
    run('gcc',*flags,'-o',str(elf))
    run('objcopy','-O','binary',str(elf),str(raw))
    (target/'program.dis').write_bytes(run('objdump','-d',str(elf)))
    (target/'size.txt').write_bytes(run('size','-A',str(elf)))
    data=raw.read_bytes()
    if len(data)>65536 or len(data)%4 or data[spec['park']:spec['park']+4]!=b'\x6f\0\0\0':
        raise ValueError('ROM size or park address')
    text=''.join('%08x\n'%v for v, in struct.iter_unpack('<I',data)).encode()
    return data,text

if __name__=='__main__':
    base=Path(__file__).resolve().parent
    work=base/'work'
    work.mkdir(exist_ok=True)
    for spec in json.loads((base/'build.json').read_text(encoding='utf8')):
        src=base/'engine/table08/sources'/spec['dir']
        with tempfile.TemporaryDirectory(dir=work) as d:
            if spec.get('modules'):
                from gsm_asm import module_text
                duplicate=Path(d)/'check'
                shutil.copytree(src,duplicate)
                for module in spec['modules']:
                    if module_text(duplicate,module)!=(src/(module+'.word.S')).read_text(encoding='utf8'):
                        sys.exit('assembly differs '+spec['name']+' '+module)
            data,text=compile_one(src,spec,Path(d))
            for ext,b in [('bin',data),('hex',text)]:
                if (base/'engine/table08/images'/(spec['name']+'.'+ext)).read_bytes()!=b:
                    sys.exit('mismatch '+spec['name']+' '+ext)
            print('identical',spec['name'])
