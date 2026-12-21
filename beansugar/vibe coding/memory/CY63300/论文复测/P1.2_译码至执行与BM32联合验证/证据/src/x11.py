from p1 import one,P
for cap in [256,64,128,512]:
 for t,w in [('M4',4),('M16',16),('M32',32),('BM16',0)]:
  a=t if cap==256 else t+'_'+str(cap)
  if cap==256:
   one(a+'_X',0,32,cap,w)
   if not P(a+'_X/DONE').exists():continue
   one(a+'_ring',1,64,cap,w)
   one(a+'_fill',4,1,cap,w)
  one(a+'_random',2,128,cap,w,8,3,16,'random')
  if P(a+'_random/DONE').exists():one(a+'_query',3,2048,cap,w,8,3,64,'random')

