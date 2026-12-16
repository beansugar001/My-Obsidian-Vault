const fs=require('fs'),crypto=require('crypto')
const dir='board_runs/20261214_153138_208341/',read=x=>fs.readFileSync(x)
const a=read(dir+'cold/cipher.bin'),w=read(dir+'cold/a.bin'),b=[0,1,2,3,140].map(n=>read('b'+n+'.bin'))
let out=['block,match'],counts={},changes=[],hist={}
let last=null
for(let i=0;i<1024;i++){
 let eq=x=>a.subarray(16*i,16*i+16).equals(x.subarray(16*i,16*i+16))
 let label=['input','pass1','pass2','pass3','pass140'][b.findIndex(eq)]||'other'
 counts[label]=(counts[label]||0)+1
 if(last!==label)changes.push([i,label])
 last=label;out.push(i+','+label)
 if(label==='other')for(let j=i*16;j<(i+1)*16;j++)if(a[j]!==b[0][j])hist[j%16]=(hist[j%16]||0)+1
}
let v=i=>w.readUInt32LE(i*4)
let ref={accepted:false,counts,header_seq:v(0),records_seq:[v(16),v(32)],stage:v(2),header_pass:v(3),record_pass:[v(18),v(34)],markers:[v(4),v(28),v(44)],stable:w.equals(read(dir+'cold/b.bin')),delta:v(21),u:v(21)/2293760,MB_s:16*2293760/v(21),first_match:w.subarray(88,104).equals(b[4].subarray(0,16)),tail:changes.slice(-5)}
fs.writeFileSync('block_matches.csv',out.join('\n')+'\n')
fs.writeFileSync('reference_only.json',JSON.stringify(ref,null,2))
console.log(ref)
