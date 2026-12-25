"""Host validation only: standard Blowfish via locally installed OpenSSL. No dependency at simulation time."""
from pathlib import Path
from ctypes import CDLL,create_string_buffer,byref,c_int,c_void_p
import struct,sys,hashlib,json
def generate(dst):
 lib=CDLL('D:/python/DLLs/libcrypto-1_1.dll')
 lib.BF_set_key.argtypes=[c_void_p,c_int,c_void_p];lib.BF_set_key.restype=None
 lib.BF_ecb_encrypt.argtypes=[c_void_p,c_void_p,c_void_p,c_int];lib.BF_ecb_encrypt.restype=None
 state=create_string_buffer(8192)
 key=b'abcdefghijklmnopqrstuvwxyz'
 lib.BF_set_key(state,len(key),key)
 test=create_string_buffer(8)
 lib.BF_ecb_encrypt(b'BLOWFISH',test,state,1)
 assert test.raw.hex()=='324ed0fef413a203'
 words=[(0x13572468^(i*0x01020304))&0xffffffff for i in range(4096)]
 initial=struct.pack('>4096I',*words)
 block=create_string_buffer(initial,len(initial))
 target=create_string_buffer(len(initial))
 dst.mkdir(exist_ok=True,parents=True)
 files={}
 for mode in [1,0]:
  for r in range(120):
   for off in range(0,len(initial),8):
    lib.BF_ecb_encrypt(byref(block,off),byref(target,off),state,mode)
   block,target=target,block
   if mode and r+1 in [1,120]:
    ram=struct.pack('<4096I',*struct.unpack('>4096I',block.raw))
    name='cipher_'+str(r+1)+'.bin'
    (dst/name).write_bytes(ram)
    files[name]=hashlib.sha256(ram).hexdigest()
 assert initial==block.raw
 (dst/'reference.json').write_text(json.dumps(files,indent=2),encoding='ascii')
 print(files)
if __name__=='__main__':generate(Path(sys.argv[1]))
