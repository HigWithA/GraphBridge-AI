export type Mode = 'M0'|'M1'|'M2'|'M3'|'M4'|'M5'
export interface Options {
  mode:Mode; algorithm:string; budget:number; k:number; encoder:string
  aliases:boolean; model:string|null; corpus:'geo'|'xquad'
}
export interface NodeInfo {type:string; name:string}
export interface Trace {node:NodeInfo; root:string; via:string|null; g:number; h:number; priority:number}
export interface Graph {
  paths:{nodes:NodeInfo[];evidence_ids:string[];cost:number}[]
  trace:Trace[]; status:string; algorithm:string; expanded:number; search_ms:number
  effective_question?:string; retrieval_attempts?:unknown[]
}
export interface Verdict {verified:boolean; reason:string; fact_supported?:boolean; citation_complete?:boolean; path_complete?:boolean}
export interface Result {
  mode:Mode; evidence:{text:string;id:string;score?:number}[]; retrieval_s:number;graph?:Graph
  answer?:string;citations?:string[];invalid_citations?:number[];model?:string|null;elapsed_s?:number
  usage?:{eval_count?:number;prompt_eval_count?:number}
  history?:{raw:string; verification:Verdict;citation_repair?:Verdict}[]
  verification?:Verdict; retry_count?:number
}
export type Chunk = {retrieval:Result}|{token:string}|{result:Result}|{error:string}

export async function checked(res:Response) {
  if(!res.ok) {
    const detail = await res.json().catch(()=>({}))
    throw new Error(typeof detail.detail==='string'?detail.detail:('HTTP '+res.status))
  }
  return res
}

// A chunk can split a UTF-8 character or contain several complete JSON lines.
export async function* lines(body:ReadableStream<Uint8Array>):AsyncGenerator<Chunk>{
  const reader=body.getReader(), decoder=new TextDecoder()
  let pending=''
  try {
    while(true){
      const {value,done}=await reader.read()
      pending+=decoder.decode(value,{stream:!done})
      const parts=pending.split('\n')
      pending=parts.pop()!
      for(const line of parts) if(line.trim()) yield JSON.parse(line)
      if(done) break
    }
    if(pending.trim()) yield JSON.parse(pending)
  } finally {reader.releaseLock()}
}

export async function ask(question:string,opts:Options,only:boolean,signal:AbortSignal,update:(e:Chunk)=>void){
  const res=await checked(await fetch(only?'/api/retrieve':'/api/chat/stream',{
    method:'POST',headers:{'Content-Type':'application/json'},signal,body:JSON.stringify({...opts,question})
  }))
  if(only) return await res.json() as Result
  if(res.body) for await(const item of lines(res.body)){
    if('error' in item) throw new Error(item.error)
    if('result' in item) return item.result
    update(item)
  }
  throw new Error('Incomplete response')
}
export function esc(text:unknown){
  return String(text??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
    .replaceAll('"','&quot;').replaceAll("'","&#39;")
}
export const ms=(seconds?:number)=>seconds==null?'—':seconds<1?(seconds*1000).toFixed(1)+' ms':seconds.toFixed(2)+' s'
