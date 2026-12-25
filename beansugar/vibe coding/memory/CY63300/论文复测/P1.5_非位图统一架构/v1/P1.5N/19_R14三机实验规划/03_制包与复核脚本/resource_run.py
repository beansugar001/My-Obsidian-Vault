"""Separate OOC synthesis results from RTL functional and cycle checks."""
import json,os,re,csv
from pathlib import Path

def area(path):
    rows={}
    for line in path.read_text(errors='replace').splitlines():
        cols=[s.strip().rstrip('*') for s in line.split('|')]
        if len(cols)>3:
            rows[cols[1]]=cols[2].replace(',','')
    def value(*names):
        for n in names:
            if n in rows:return float(rows[n])
        raise ValueError('check report headings '+str(names))
    return dict(LUT=value('Slice LUTs','CLB LUTs'),FF=value('Slice Registers','CLB Registers'),
                BRAM=value('Block RAM Tile'),DSP=value('DSPs','DSP48E1 only','DSP48E2 only'))

def synthesize(root,env,command):
    from dispatch import encode,save,stamp,sha,inventory
    folder=root/'work/synthesis'
    part=os.getenv('R14_PART','xc7z020clg400-1')
    signature=sha(inventory())+' '+part+' '+str(env['tools']['vivado'])
    state={'device':part,'type':'synthesis only','signature':signature,'cases':{}}
    marker=folder/'status.json'
    if marker.exists():
        old=json.loads(marker.read_bytes())
        if old.get('signature')==signature:state=old
    script=Path(__file__).resolve().with_name('synth.tcl')
    cases=['BASE','IDX','LX'] if (root/'config/package.txt').read_text().strip()=='R14A' else ['BASE','BF','IDX','DUAL']
    for name in cases:
        case=folder/name
        previous=state['cases'].get(name,{})
        files=['util.rpt','hierarchy.rpt','estimated_timing.rpt','synth.txt']
        if previous.get('status')=='PASS' and all((case/f).exists() and sha((case/f).read_bytes())==previous['hashes'][f] for f in files):
            continue
        if case.exists():
            case.rename(folder/(name+'_'+stamp()))
        case.mkdir(parents=True)
        try:
            print('Synthesis',name,part,flush=True)
            command(case,env,'vivado',['-mode','batch','-source',str(script),'-tclargs',str(root),part,name],'synth.txt')
            if 'R14_SYNTH_OK '+name+' '+part not in (case/'synth.txt').read_text(errors='replace'):
                raise ValueError('no synthesis completion marker')
            state['cases'][name]=dict(status='PASS',area=area(case/'util.rpt'),
                                      hashes={f:sha((case/f).read_bytes()) for f in files})
        except Exception as exc:
            state['cases'][name]=dict(status='FAILED',reason=str(exc))
            print(name,exc)
        save(marker,encode(state))
    complete=all(s['status']=='PASS' for s in state['cases'].values())
    state['status']='PASS' if complete else 'INCOMPLETE'
    save(marker,encode(state))
    if complete:
        with (folder/'resources.csv').open('w',newline='',encoding='utf-8-sig') as f:
            w=csv.writer(f)
            w.writerow(['variant','resource','used','delta_from_base'])
            for k,v in state['cases'].items():
                for resource,used in v['area'].items():
                    w.writerow([k,resource,used,used-state['cases']['BASE']['area'][resource]])
    return complete
