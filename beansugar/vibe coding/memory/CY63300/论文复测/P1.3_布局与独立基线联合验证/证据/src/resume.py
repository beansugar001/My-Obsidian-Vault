from shortpid import run,P,shutil,time
for cap in [64,128,512]:
 for t,w in [('BM32',0),('M32',32)]:
  a=t+'_'+str(cap)
  for i in range(600):
   if P(a+'_random/DONE').exists():break
   time.sleep(1)
  if shutil.disk_usage('C:/').free<400000000:raise SystemExit('disk')
  if a=='BM32_64':a='BM32_64_retry'
  if not P(a+'_fill').exists():run(a+'_fill',4,1,cap,w,8,3,16,'random')
