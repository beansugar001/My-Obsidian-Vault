from build import *
from rtl import rtl
for g in 'ABC':
    root=out/('R14'+g)
    rtl(g)
    if g=="A":
        from lx import patch
        patch(root)
    ref=root/'ref'
    ref.mkdir(exist_ok=True)
    if g=='C':
        for f in ['corpus.json','author.c']:shutil.copy(here.parent/'R11'/f,ref)
    else:shutil.copy(here/'refs.py',ref)
    taskfile=root/'config/tasks.json'
    tasks=json.loads(read(taskfile))
    if g=='A':
        for task in tasks:
            if 'TRACE_PASS' not in task['defs']: task['defs'].append('TRACE_PASS')
        dump(taskfile,tasks)
    sys.path.insert(0,str(root/'engine/common'))
    shutil.copy(here/'audit.py',root/'engine/common/audit.py')
    if 'audit' in sys.modules:del sys.modules['audit']
    import audit
    report=[]
    for t in tasks:
        if 'formal' not in t:continue
        for mode in ['smoke','formal']:
            key=t[mode]['img']
            buf=(here/'offline'/(key+'.ram')).read_bytes()
            audit.validate(t,mode,buf)
            report.append(dict(image=key,sha256=digest(root/'engine/table08/images'/(key+'.bin')),function='PASS',mode='ISS_ONLY',rounds=t[mode]['rounds']))
    dump(root/'config/iss_function.json',report)
    print(g,len(report),'PASS')
