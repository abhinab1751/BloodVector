import { samples, search, words } from './search.mjs'
const $=selector=>document.querySelector(selector)
let records=[...samples], engine
const results=$('#hits'), query=$('#q'), status=$('#engine-status')
const mode=$('#algorithm')
function run(){
  if(!engine)return
  results.replaceChildren()
  const ef=Number(mode.value)
  status.textContent='BloodVector · WebAssembly · '+records.length+' memories · '+(ef?'HNSW (ef 6)':'Exact')
  if(!words(query.value).length){results.textContent='Enter at least one letter or number.';return}
  try{
    const hits=search(engine,records,query.value,Number($('#k').value),ef)
    if(hits[0].distance>=1){
      results.textContent=ef?'No overlap found. Try exact search or a different word.':'No shared words. Try “Python” or “football”.'
      return
    }
    for(const {index,distance} of hits){
      if(distance>=1)continue
      const row=document.createElement('div'),score=document.createElement('output')
      row.className='hit'
      score.textContent=(1-distance).toFixed(3)
      row.append(document.createTextNode(records[index]),score)
      results.append(row)
    }
  }catch(error){
    results.textContent='Search failed. Try a shorter query or reload this page.'
    console.error(error)
  }
}
$('#ask').onsubmit=e=>{e.preventDefault();run()}
$('#k').onchange=mode.onchange=run
document.querySelectorAll('#play .chips button').forEach(b=>b.onclick=()=>{query.value=b.textContent;run()})
$('#add').onsubmit=e=>{
  e.preventDefault()
  const input=$('#memory'), note=input.value.trim()
  if(!words(note).length){$('#note').textContent='Include a letter or number.';return}
  if(records.length>=32){$('#note').textContent='Collection full. Reset to add more.';return}
  if(records.includes(note)){$("#note").textContent="That memory already exists.";return}
  records.push(note)
  input.value=''
  query.value=note
  $('#note').textContent='Memory added. Try a query that shares one of its words.'
  run()
}
$('#reset').onclick=()=>{
  records=[...samples];query.value='Python development';$('#memory').value=''
  $('#note').textContent='Sample memories restored.';run()
}
try{
  const response=await fetch(new URL('./bloodvector.wasm',import.meta.url))
  if(!response.ok)throw Error('Engine download failed')
  engine=await WebAssembly.compile(await response.arrayBuffer())
  $('#play fieldset').disabled=false
  run()
}catch(error){
  status.textContent='BloodVector could not start.'
  results.textContent='Reload this page in a browser with WebAssembly enabled.'
  console.error(error)
}
