p.write_text(p.read_text().replace(' if route:artifacts', ''' cacheable=cmd[0]=='vvp' and any(x.startswith('+ROM=') for x in cmd) and job in ('run','audit') and not any(x.startswith('+VCD=') for x in cmd)
 if cacheable:
  marker=P(log+'.ok')
  key=[sys.version,sha('manifest.json'),sha('tools.log'),list(cmd),sha(next(x[5:] for x in cmd if x.startswith('+ROM='))),sha(shutil.which('vvp')),sha(shutil.which('iverilog'))]
  if os.getenv('D2_CONT'):
   for prev in sorted((root/'out').glob(job+'_*'+'/'+marker.name),reverse=True):
    try:
     if json.loads(prev.read_text())==[key,sha(prev.parent/log)]:
      shutil.copyfile(prev.parent/log,log);shutil.copyfile(prev,marker)
      with open('commands.txt','a') as f:print('REUSE',prev,file=f)
      return
    except (ValueError,OSError):continue
 if route:artifacts''').replace(" if job=='run' and (cmd[0]", """ if cacheable and 'pass=1' in P(log).read_text(errors='replace'):marker.write_text(json.dumps([key,sha(log)]))
 if job=='run' and (cmd[0]"""))

