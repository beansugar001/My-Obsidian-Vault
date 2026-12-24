import json,sys,subprocess as sp,hashlib
from pathlib import Path
p=Path(sys.argv[1])/'R6'
rows=[]
for t in json.loads((p/'config/tasks.json').read_text(encoding='utf8'))['tasks']:
    d=Path(sp.check_output([sys.executable,'-B','manual.py',t['group'],'full'],cwd=p,text=True).strip())
    assert d.is_dir(),d
    cmd=(d/'go.f').read_text()
    defs=(d/'x.f').read_text()
    assert '_diag' not in cmd and t['img']+'.hex' in cmd and '-runall' in cmd
    assert ('R6_POP' in defs)==t.get('pop',False)
    if t["mode"]=='irq':assert 'MAXCYC=10000500000' in cmd and 'TARGET_IRQS=100000' in cmd
    else:assert 'BOOT=0' in cmd and ('PARK=%x'%t['park']) in cmd
    rows.append(dict(group=t['group'],args=cmd,compile=defs,elab=(d/'e.f').read_text()))
    print(t['group'],'formal config verified', 'args',cmd.count('-testplusarg'))
(p.parent/'manual_settings.json').write_text(json.dumps(rows,indent=2),encoding='utf8')
