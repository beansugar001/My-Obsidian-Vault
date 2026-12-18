from pathlib import Path as P
import shutil,hashlib,json,zipfile
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for k in ['TIV','TVII']:
 a=P('build2')/k
 shutil.copytree('d2src/'+k,a,dirs_exist_ok=True)
 e=a/'engine'
 iv=k=='TIV'
 if not iv:
  f=(e/'fault.S').read_text()
  g=(e/'normal.S').read_text()
  (e/'normal.S').write_text(g.replace('fault_insn:\nfault_recov:\n',f[f.index('#if FAULT_CASE != 0'):f.index('    j main_loop\n\nfinish_fw:')]))
  (e/'fault.S').unlink()
  p=e/'run.py'
  s=p.read_text().replace("if source=='history'","if source=='history' or k in cases").replace('def parse(','''cases="BND UAF DF PROV ILLOP FLOW GEN".split()
def parse(''').replace(' return dict(source=', ''' if k in cases:
  v=lambda x:int(faults[x])
  if not (v("entered")==v("recovered")==1 and v("f_start")<=v("f_alarm")<=v("f_entry")<=v("f_recov") and v("f_entry")-v("f_start")==v("entry_lat") and v("f_recov")-v("f_start")==v("recov_lat") and int(q["fault_handled"])>=1):raise ValueError(faults)
  P(k+"_fault.json").write_text(__import__("json").dumps([q,faults],indent=2))
 return dict(source=''').replace("for k in ['BASE','SEHTAG']:","for i,k in enumerate(['BASE','SEHTAG']+cases):").replace("'-nostdlib'","'-DFAULT_CASE='+str(max(0,i-1)),'-DHANDLER_MODE=2','-nostdlib'").replace("'+SCENE=normal'","'+SCENE='+('normal' if i<2 else k)").replace("  run('vvp'",'''  if i>=2:args+=['+INJECT_AT_IRQ=5','+FAULT_PC='+syms['fault_insn'],'+FAULT_RECOV='+syms['fault_recov']]
  run('vvp' ''').replace("save('normal_IRQ',result)","save('normal_IRQ',result[:2]);save('all_IRQ',result)").replace("for x in result)","for x in result[:2])")
  s=s.replace("'pilot':(25,100000)","'audit':(81,1024)")
  exec(P('scene2.py').read_text())
  p.write_text(s)
 else:
  p=e/'main.py'
  exec(P('ivcache2.py').read_text())
  for fn in ['stream.py','iv.py']:
   p=e/fn
   s=p.read_text().replace(' if full else (19,10,1)',' if full else ((37,12,2) if __import__("sys").argv[1]=="audit" else (19,10,1))').replace(' if full else (10,19,1)',' if full else ((12,37,2) if __import__("sys").argv[1]=="audit" else (10,19,1))').replace('1000 if full else 10,100000 if full else 19','1000 if full else (12 if __import__("sys").argv[1]=="audit" else 10),100000 if full else (37 if __import__("sys").argv[1]=="audit" else 19)')
   p.write_text(s)
 for p in [*a.glob('*.cmd'),*a.glob('00*'),*e.glob('*.cmd')]:p.unlink()
 for p in [a/'docs/delivery.py',e/'TASK.md']:p.unlink(missing_ok=True)
 p=e/'README.md'
 lines=p.read_text(encoding='utf8').splitlines()
 p.write_text('# D2 计量说明\n仅按顶层说明运行。手动教程仅作观察。\n'+('\n'.join(lines[7:]) if iv else '\n'.join(x for x in lines if x.startswith(('3.','4.')))+'\n历史仅单列。新测沿用 12 月 16 日 t7_joint_fw.S 的七个条件分支，合入修订的 normal.S，全保存处理，IRQ 5 后单次触发。核对各 *_fault.json、原始日志和处理次数。硬件码、额外告警与预期分类须人工复核。'),encoding='utf8')
 m='manifest.json' if iv else 'manifest.txt'
 data={x.relative_to(e).as_posix():sha(x) for x in sorted(e.rglob('*')) if x.is_file() and x.name!=m}
 (e/m).write_text(json.dumps(data,indent=2) if iv else ''.join(h+'  '+n+'\n' for n,h in data.items()),encoding='utf8')
 exec(P('wrap2.py').read_text(encoding='utf8'))

