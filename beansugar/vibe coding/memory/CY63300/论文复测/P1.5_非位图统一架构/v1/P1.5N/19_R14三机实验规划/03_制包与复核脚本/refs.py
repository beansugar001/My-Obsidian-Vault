"""Generate independent benchmark data with OpenSSL. No cryptographic work in simulator host scripts."""
import ctypes as ct
from pathlib import Path
import struct,json,hashlib,sys
def aes(folder):
    key=bytes(range(16))
    data=bytearray(struct.pack('<4096I',*[(i*0x04030201 & 0xffffffff)^0xa55a1234 for i in range(4096)]))
    data[:32]=bytes(range(0,256,17))+bytes(16)
    for code,op in [('E','encrypt'),('D','decrypt')]:
        state=ct.create_string_buffer(1024)
        assert getattr(lib,'AES_set_'+op+'_key')(key,128,state)==0
        fun=getattr(lib,'AES_'+op)
        fun.restype=None
        known=[bytes(range(0,256,17)),bytes.fromhex('69c4e0d86a7b0430d8cdb78070b4c55a')]
        result=ct.create_string_buffer(16)
        fun(known[code=='D'],result,state)
        assert result.raw==known[code=='E']
        block=ct.create_string_buffer(bytes(data),len(data))
        checks=[]
        for r in range(1,141):
            for offset in range(0,len(data),16):
                ptr=ct.byref(block,offset)
                fun(ptr,ptr,state)
            check=2166136261
            for v, in struct.iter_unpack('<I',block.raw):
                check=((check^v)*16777619)&0xffffffff
            checks.append('%08x'%check)
            if r in (1,140):
                (folder/(code+str(r)+'.bin')).write_bytes(block.raw)
        (folder/(code+'.txt')).write_text('\n'.join(checks)+'\n',encoding='ascii')

def blowfish(folder):
    state=ct.create_string_buffer(8192)
    lib.BF_set_key(state,26,b'abcdefghijklmnopqrstuvwxyz')
    answer=ct.create_string_buffer(8)
    lib.BF_ecb_encrypt(b'BLOWFISH',answer,state,1)
    assert answer.raw.hex()=='324ed0fef413a203'
    for seed in (0x13572468,0x14b01225):
        msg=struct.pack('>4096I',*[(i*0x01020304 & 0xffffffff)^seed for i in range(4096)])
        buf=ct.create_string_buffer(msg,len(msg))
        for r in range(1,121):
            for offset in range(0,len(msg),8):
                ptr=ct.byref(buf,offset)
                lib.BF_ecb_encrypt(ptr,ptr,state,1)
            if r in (1,120):
                (folder/f'{seed}_{r}.bin').write_bytes(struct.pack('<4096I',*struct.unpack('>4096I',buf.raw)))

if __name__=='__main__':
    lib=ct.CDLL(sys.argv[1])
    path=Path(sys.argv[3])
    path.mkdir(exist_ok=True,parents=True)
    {'A':aes,'B':blowfish}[sys.argv[2]](path)
