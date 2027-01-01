import fs from 'node:fs'
import {samples,encode,search} from '../dist/search.mjs'
import assert from 'node:assert/strict'
const module=await WebAssembly.compile(fs.readFileSync(new URL('../dist/bloodvector.wasm',import.meta.url)))
assert.throws(()=>search(module,samples,'  !',1))
assert.throws(()=>search(module,samples,'test',9))
for(const docs of [samples,[...samples,'I love football and Python','I drink tea before coding','भारत Kolkata tea']]){
 for(const q of ['Python development','Weekend football','Dark mode','Python tests','football Python','pytest','unmatched','भारत','tea tea coding','I prefer Python for development.']){
  const {values,width}=encode(docs,q)
  const rows=Array.from({length:docs.length+1},(_,i)=>Array.from(values.slice(i*width,(i+1)*width)))
  for(const k of [1,3,5])for(const ef of [0,6])
   console.log(JSON.stringify({rows,k,ef,hits:search(module,docs,q,k,ef)}))
 }
}
