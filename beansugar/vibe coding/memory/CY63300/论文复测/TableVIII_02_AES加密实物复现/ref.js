const fs=require('fs'),c=require('crypto')
function enc(b,key){const a=c.createCipheriv('aes-128-ecb',key,null);a.setAutoPadding(false);return Buffer.concat([a.update(b),a.final()])}
let key=Buffer.from([...Array(16).keys()]),b=Buffer.alloc(16384)
for(let i=0;i<4096;i++)b.writeUInt32LE((Math.imul(i,0x4030201)^0xa55a1234)>>>0,4*i)
for(let i=0;i<16;i++)b[i]=17*i
b.fill(0,16,32)
for(const [name,k,p] of [['fips',key,b.subarray(0,16)],['zero',Buffer.alloc(16),Buffer.alloc(16)],['repo',Buffer.from('2b7e151628aed2a6abf7158809cf4f3c','hex'),Buffer.from('3243f6a8885a308d313198a2e0370734','hex')]]) console.log(name,enc(p,k).toString('hex'))
for(let i=0;i<=140;i++){
 if([0,1,2,3,140].includes(i)){fs.writeFileSync('b'+i+'.bin',b);console.log(i,b.subarray(0,16).toString('hex'),c.createHash('sha256').update(b).digest('hex'))}
 b=enc(b,key)
}
