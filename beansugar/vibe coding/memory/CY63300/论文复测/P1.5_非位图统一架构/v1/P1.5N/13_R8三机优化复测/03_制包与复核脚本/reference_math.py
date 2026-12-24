"""Independent per-round references for the 6:3:1 fixed point workload."""
import math
from fractions import Fraction

def q8_root(initial,nearest=False):
    x=initial*256
    for _ in range(12):
        square=x*x//256
        numerator=square*x//256-3*square+x-3*256
        denominator=3*square-6*x+256
        exact=Fraction(numerator*256,denominator)
        delta=int(exact)
        if nearest and abs(exact-delta)>=Fraction(1,2):
            delta+=1 if exact>0 else -1
        if not delta:break
        x-=delta
    # The exact root is 3. Check the discretisation against it independently.
    if abs(x-3*256)>1:raise ArithmeticError(x)
    return x

def checkpoints(variant, groups, rounds):
    angles=[round(math.radians(i)*65536) for i in range(360)]
    assert all((i*9370165+4096)//8192==value for i,value in enumerate(angles))
    result=2166136261
    roots=[q8_root(n,variant in ('M2','M3')) for n in (4,5)]
    if variant in ('M2','M3') and roots!=[768,768]:raise ArithmeticError(roots)
    trace=[]
    for r in range(rounds):
        for n in range(r*10000,r*10000+groups):
            for j in range(6):
                y=math.isqrt((n*37+j)&65535)
                result=((result^y)*16777619)&0xffffffff
            for j in range(3):
                deg=(n+j)%360
                y=deg*1144 if variant=='M0' else angles[deg]
                result=((result^y)*16777619)&0xffffffff
            result=((result^roots[n%2])*16777619)&0xffffffff
        trace.append(result)
    return trace
