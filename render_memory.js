// Injected only into the Render HTML. No network, no raw question/answer storage.
async function browserMemory(options){
 const d=JSON.parse(options.body), labels=(/*GUIDE_LABELS*/{})[d.campus]
 if(!labels||!d.consent)throw Error('Invalid scope')
 const k='wyq-public-v1:'+d.campus
 const ids=v=>Array.isArray(v)?v.filter(i=>Object.hasOwn(labels,i)):[]
 let record=JSON.parse(sessionStorage.getItem(k)||'null')
 let recent=record && record.expires>Date.now()?ids(record.ids):[]
 let saved=ids(JSON.parse(localStorage.getItem(k)||'[]'))
 if(['visit','save','forget'].includes(d.action)&&!Object.hasOwn(labels,d.topic))throw Error('Invalid topic')
 if(d.action==='visit'){recent=[d.topic,...recent.filter(i=>i!==d.topic)].slice(0,12);sessionStorage.setItem(k,JSON.stringify({ids:recent,expires:Date.now()+1800000}))}
 if(d.action==='clear'||d.action==='reset'){recent=[];sessionStorage.removeItem(k)}
 if(d.action==='save'||d.action==='forget'||d.action==='reset'){
  saved=d.action==='reset'?[]:saved.filter(i=>i!==d.topic)
  if(d.action==='save')saved.push(d.topic)
  localStorage.setItem(k,JSON.stringify(saved))
 }
 return {ok:true,json:async()=>({recent,saved,topics:labels})}
}
