from p1 import one,P
for cap in [64,128,512]:
 for tag,w in [('W4',4),('W16',16),('W32',32),('B16',0)]:
  name=f'{tag}_{cap}'
  one(name+'_random',2,128,cap,w,8,4,16,'random')
  if P(name+'_random/DONE').exists():one(name+'_query',3,2048,cap,w,8,4,64,'random')
