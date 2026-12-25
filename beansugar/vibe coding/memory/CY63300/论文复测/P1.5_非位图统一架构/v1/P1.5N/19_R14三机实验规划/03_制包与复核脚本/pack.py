from build import *
def pack(g,tag):
    pkg='R14'+g
    d=out/pkg
    dest=here/tag
    dest.mkdir(exist_ok=True)
    for f in (src/'R11S').glob('0[1-5]_*'):
        shutil.copy(f,d)
    for name in ['dispatch.py','audit.py','resource_run.py','synth.tcl']:
        if name in ['resource_run.py','synth.tcl'] and g=='C':continue
        if (here/name).exists():shutil.copy(here/name,d/'engine/common')
    if (here/'review.py').exists():shutil.copy(here/'review.py',d)
    if (here/'docs.py').exists():
        from docs import docs
        docs(g,d)
    write(d/'config/package.txt',pkg+'\n')
    files=sorted(f for f in d.rglob('*') if f.is_file() and f.name!='SHA256SUMS.txt' and '__pycache__' not in f.parts)
    manifest=d/'SHA256SUMS.txt'
    write(manifest,''.join(digest(f)+'  '+f.relative_to(d).as_posix()+'\n' for f in files))
    fn=dest/(pkg+'_'+dict(A='AES',B='Unified',C='Search')[g]+'.zip')
    with zipfile.ZipFile(fn,'x',zipfile.ZIP_DEFLATED) as z:
        for f in files+[manifest]:z.write(f,f.relative_to(out).as_posix())
    print(fn,digest(fn))
if __name__=='__main__':
    for g in 'ABC':pack(g,sys.argv[1])
