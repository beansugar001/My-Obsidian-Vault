"""Run from the original, trusted delivery directory. Never extracts or executes return files."""
from pathlib import Path
import argparse,zipfile,sys,json
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'engine/common'))
from dispatch import PACK, TASKS, inventory, sha, check, compare, csvdata, require, FILES
from env_check import verify_sha256sums

def replay(path,diagnostic):
    require(verify_sha256sums()['ok'],'original package changed')
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        require(len(names)==len(set(names)) and z.testzip() is None,'ZIP error')
        root,={n.split('/')[0] for n in names}
        def read(k):return z.read(root+'/'+k)
        expected={root+'/SHA256SUMS.txt'}
        for line in read('SHA256SUMS.txt').decode().splitlines():
            h,name=line.split('  ',1)
            require(sha(read(name))==h and root+'/'+name not in expected,'corrupt '+name)
            expected.add(root+'/'+name)
        require(expected==set(names),'unexpected files')
        s=json.loads(read('summary.json'))
        require(read('inputs.txt')==inventory() and sha(inventory())==s['inputs'],'version mismatch')
        require(s['package']==PACK and json.loads(read('tasks.json'))==TASKS,'task mismatch')
        require(s['status']==('SMOKE_ONLY' if diagnostic else 'FULL_DONE') and not s['error'],'not requested completion type')
        rows=[]
        for mode in (['smoke'] if diagnostic else ['smoke','formal']):
            states=json.loads(read('work/'+mode+'/state.json'))
            require(states==s['states'][mode],'summary mismatch')
            for task in TASKS:
                if mode not in task:continue
                key=task['id']
                def take(f):return read('work/'+mode+'/runs/'+key+'/'+f)
                mark=json.loads(take('status.json'))
                require(mark['status']=='PASS' and mark['inputs']==s['inputs'],'invalid evidence '+key)
                for file in FILES+[task[mode]['img']+'.hex']:
                    require(mark['files'][file]==sha(take(file)),file)
                result=check(task,mode,take)
                require(result==states[key]['rows'],'raw evidence mismatch')
                rows.extend(result)
                print(mode,key,'PASS',[(r['item'],round(r['unit_cycles'],6),r['both_in5']) for r in result])
        require(csvdata(rows)==read('metrics.csv') and csvdata(compare(rows))==read('comparison.csv'),'CSV discrepancy')
        if PACK=='R14B' and not diagnostic:
            res=s['synthesis']
            require(isinstance(res,dict) and res.get('status')=='PASS','functional result only, resources incomplete')
            for k in ('BASE','BF','IDX','DUAL'):
                for name,h in res['cases'][k]['hashes'].items():
                    require(sha(read('work/synthesis/'+k+'/'+name))==h,'resource evidence')
        print(PACK,s['status'],'verified',len(expected)-1,'hashes')
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('zip',type=Path)
    parser.add_argument('--smoke',action='store_true')
    args=parser.parse_args()
    replay(args.zip,args.smoke)
