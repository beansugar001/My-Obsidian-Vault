"""Additional functional regression on separate test copies. No timing numbers used."""
from pathlib import Path
from rebuild import compile_one
import sys,shutil,subprocess,os,json,hashlib,struct
p=Path(sys.argv[1]).resolve()
src=p/'qa/R12H'
test=p/'extra'
test.mkdir()
specs=json.loads((src/'build.json').read_text())
os.environ['RISCV_PREFIX']='D:/project/tools/xpack-riscv-none-embed-gcc-8.3.0-2.3/bin/riscv-none-embed-'
results=[]
for num,expr in enumerate(['0u','0xffffffffu','i*0x9e3779b9u']):
    raw=b''.join(struct.pack('<I',[0,0xffffffff,(i*0x9e3779b9)&0xffffffff][num]) for i in range(8192))
    ref=hashlib.sha1(raw).digest()
    for i in range(1,6):
        k='H%d_diag'%i
        spec,=[s for s in specs if s['name']==k]
        dest=test/(k+'_'+str(num))
        dest.mkdir()
        for f in (src/'engine/table08/sources'/k).iterdir():
            if f.suffix in ('.S','.c','.ld'):shutil.copyfile(f,dest/f.name)
        main=dest/'main.c'
        code=main.read_text()
        assert code.count('__builtin_bswap32(x^0x55aa33cc)')==1
        main.write_text(code.replace('__builtin_bswap32(x^0x55aa33cc)',expr))
        compile_one(dest,spec,dest)
        out=dest/'output.ram'
        subprocess.run([str(p/'offline/iss_rv32im.exe'),str(dest/'program.bin'),'0','0x3ff4','0x20000000','65536',str(out)],check=True,stdout=subprocess.PIPE)
        r=out.read_bytes()
        assert r[0x4000:0xc000]==raw and r[16:36]==ref and struct.unpack_from('<5I',r,0xf100)==struct.unpack('>5I',ref)
        results.append(dict(message=expr,variant=k,digest=ref.hex(),ok=True))
(test/'check.json').write_text(json.dumps(results,indent=2))
print('Additional RV32IM functionality only:',len(results),'PASS')
