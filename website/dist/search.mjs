// Only text preprocessing runs in JS. Store, graph, cosine and top-k live in Blood.
export const samples = [
  'I prefer Python for development.', 'I write Python tests with pytest.',
  'I use a Mac for development.', 'I play football on weekends.',
  'My weekend starts with football practice.', 'I prefer dark mode in my editor.',
  'My phone switches to dark mode at night.', 'I run tests before I commit code.'
]
export const words = text => text.normalize('NFKC').toLowerCase().match(/[\p{L}\p{N}]+/gu) || []
export function encode(records, query) {
  const rows = [...records, query].map(words)
  if (rows.some(r => !r.length)) throw Error('Enter at least one letter or number.')
  const vocabulary = new Map([...new Set(rows.flat())].map((w,i)=>[w,i]))
  const width = vocabulary.size
  if (width>4096 || records.length>32) throw Error('This collection is too large for the playground.')
  const values = new Float32Array(width*rows.length)
  rows.forEach((row,i)=>row.forEach(w=>values[i*width+vocabulary.get(w)]++))
  return {values,width}
}

export function search(module, records, query, k, ef=0) {
  if(!Number.isInteger(k)||k<1||k>records.length||!Number.isInteger(ef)||ef<0) throw Error('Invalid search settings.')
  const {values,width}=encode(records,query)
  // Short-lived instance gives each request isolated memory, including after traps.
  const e = new WebAssembly.Instance(module).exports
  e.__wasm_call_ctors?.()
  const src=e.blood_alloc(values.byteLength,16)>>>0
  const dst=e.blood_alloc(k*16,16)>>>0
  if(!src||!dst) throw Error('WebAssembly allocation failed.')
  new Float32Array(e.memory.buffer,src,values.length).set(values)
  const count=e.bv_search(src,values.length,width,k,ef,dst,k*2)
  if(count!==k) throw Error('The engine rejected this search.')
  const out=new Float64Array(e.memory.buffer,dst,k*2)
  return Array.from({length:k},(_,i)=>{
    const index=out[2*i], distance=out[2*i+1]
    if(!Number.isInteger(index)||!records[index]||!Number.isFinite(distance)) throw Error('Invalid engine response.')
    return {index,distance}
  })
}
