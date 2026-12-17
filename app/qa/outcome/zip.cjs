const assert=require('node:assert/strict');const {inflateRawSync}=require('node:zlib');
function zipEntries(b){const end=b.lastIndexOf(Buffer.from('504b0506','hex'));assert(end>=0,'ZIP directory absent');let pos=b.readUInt32LE(end+16);const entries=new Map();
for(let i=0;i<b.readUInt16LE(end+10);i++){assert.equal(b.readUInt32LE(pos),0x02014b50);const nameLen=b.readUInt16LE(pos+28), name=b.toString('utf8',pos+46,pos+46+nameLen), at=b.readUInt32LE(pos+42), start=at+30+b.readUInt16LE(at+26)+b.readUInt16LE(at+28);assert.equal(b.readUInt32LE(at),0x04034b50);const bytes=b.subarray(start,start+b.readUInt32LE(pos+20)), method=b.readUInt16LE(pos+10);assert([0,8].includes(method));const raw=method===8?inflateRawSync(bytes):bytes;assert.equal(raw.length,b.readUInt32LE(pos+24));entries.set(name,raw);pos+=46+nameLen+b.readUInt16LE(pos+30)+b.readUInt16LE(pos+32);}
return entries;}
module.exports={zipEntries};
