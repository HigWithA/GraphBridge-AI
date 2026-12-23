import {ask, checked, esc, ms, type Mode, type Result, type Options} from './api.js'
import {icon,logo,landscape} from './art.js'
import {drawGraph, charts} from './visual.js'

const el=(s:string)=>document.querySelector<HTMLElement>(s)!
const page=el('#page')
const modes:Mode[]=['M0','M1','M2','M3','M4','M5']
const names=['Base LLM','Standard RAG','Cross-lingual RAG','Graph Search','Learned Ranking','GraphBridge AI']
const examples=['Which district does Baramchal Union belong to?','কুশখালী ইউনিয়নটি কোন উপজেলায় অবস্থিত?','Which district does Baramchxl Union belong to?']
type Turn={q:string; opts:Options; result?:Result; partial?:Result; text?:string; error?:string; only:boolean}
type Thread={id:string; turns:Turn[]}
function load<T>(key:string,fallback:T):T{
  try{return JSON.parse(localStorage.getItem('gb-'+key)||'null')??fallback}catch{return fallback}
}
let notice=0
function toast(message:string){
  el('#toast').textContent=message
  clearTimeout(notice)
  notice=window.setTimeout(()=>el('#toast').textContent='',3200)
}
function save(key:string,value:unknown){
  try{localStorage.setItem('gb-'+key,JSON.stringify(value))}catch{toast(t('浏览器存储空间不足','Browser storage unavailable'))}
}
const opts=load<Options>('config',{mode:'M5',k:5,budget:32,algorithm:'astar',aliases:true,encoder:'concept',model:null,corpus:'geo'})
let en=load('en',false),theme=load('theme','system')
const t=(cn:string,english:string)=>en?english:cn
const threads=load<Thread[]>('history',[])
let thread:Thread={id:'',turns:[]},view='chat',draft='',only=false,model='',online=false,models:string[]=[]
let active:AbortController|undefined,compare:Turn[]=[],selected=new Set<Mode>(['M0','M2','M5'])
let focused:Turn|undefined,cleanup:undefined|(()=>void)
const busy=()=>!!active
const button=(id:string,title:string,symbol:string)=>`<button data-do="${id}" class="small" title="${title}" aria-label="${title}">${icon(symbol)}</button>`
function links(){return {chat:t('智能问答','Chat'),graph:t('推理路径','Reasoning'),compare:t('模型对比','Compare'),chart:t('实验分析','Experiments'),settings:t('系统设置','Settings')}}
function shell(){
  document.documentElement.lang=en?'en':'zh-CN'
  const dark=theme==='dark'||(theme==='system'&&matchMedia('(prefers-color-scheme:dark)').matches)
  document.documentElement.dataset.theme=dark?'dark':'light'
  const title=Object.entries(links()).find(([k])=>k===view)![1]
  document.title=title+' · GraphBridge AI'
  el('#side').innerHTML=`<div class="brand">${logo}GraphBridge <b>AI</b></div>
    <button class="primary new" data-do="new">${icon('plus')}${t('新建对话','New chat')}</button>
    <nav>${Object.entries(links()).map(([k,n])=>`<button data-view="${k}" class="${view===k?'on':''}">${icon(k)}${n}</button>`).join('')}</nav>
    <div class="recent">${t('最近对话','RECENT')}</div><div class="threads">${threads.map(item=>`<div class="thread ${item.id===thread.id?'current':''}"><button data-id="${esc(item.id)}">${esc(item.turns[0].q)}</button>${button('del:'+item.id,t('删除','Delete'),'close')}</div>`).join('')||`<small>${t('暂无对话记录','No recent chats')}</small>`}</div>
    <div class="foot"><a href="https://github.com/HigWithA/GraphBridge-AI" target="_blank" rel="noopener">GitHub ${icon('arrow')}</a><small>v0.6.0</small></div>`
  el('#bar').innerHTML=`${button('menu',t('导航','Navigation'),'menu')}<strong>${title}</strong><span class="spacer"></span>
    <button data-do="health" class="health" title="${t('重新检查连接','Refresh connection')}"><i class="${online?'live':''}"></i>${online?esc(opts.model||model):t('检查 Ollama','Check Ollama')}</button>
    <button data-do="lang">${en?'中文':'EN'}</button>${button('theme',t('切换主题','Toggle theme'),dark?'sun':'moon')}`
}
async function health(){
  try{
    const status=await (await checked(await fetch('/api/health'))).json()
    model=status.model
    online=status.ollama==='ready'
    try{models=(await (await checked(await fetch('/api/models'))).json()).models}catch{models=[]}
    if(opts.model) online=models.includes(opts.model)
  }catch{online=false}
  shell()
  if(view==='settings') settings()
}
function select(key:string,label:string,current:string,values:string[],labels=values){
  return `<label>${label}<select data-field="${key}">${values.map((v,i)=>`<option value="${esc(v)}" ${current===v?'selected':''}>${esc(labels[i])}</option>`).join('')}</select></label>`
}
function modePicker(){
  const list=opts.corpus==='geo'?modes:modes.slice(0,3)
  return select('mode','',opts.mode,list,list.map((m,i)=>m+' · '+names[i])).replace('<select','<select aria-label="Mode"')
}
function composer(){
  return `<form id="composer"><textarea id="question" maxlength="1500" rows="2" aria-label="Question" placeholder="${t('输入英文或孟加拉语问题…','Ask a question in English or Bengali…')}">${esc(draft)}</textarea>
    <div class="tools">${view==='chat'?modePicker():''}<button type="button" data-do="only" aria-pressed="${only}" class="pill ${only?'on':''}">${icon('graph')}${t('仅检索','Retrieval only')}</button>
    <span class="spacer"></span><button type="submit" class="primary send" aria-label="${busy()?t('停止','Stop'):t('发送','Send')}">${icon(busy()?'stop':'send')}</button></div></form>`
}
function hero(){
  const titles=[t('两跳推理','Two-hop search'),t('跨语言检索','Cross-language'),t('拼写纠错','Spelling repair')]
  const questions=opts.corpus==='geo'?examples:['How many points did the Panthers defense surrender?']
  return `<div class="hero"><div class="banner">${landscape()}<div class="eyebrow">GRAPHBRIDGE &nbsp;/&nbsp; ${opts.corpus==='geo'?'GEO':'XQUAD'}</div>
    <h1>${t('从一个问题开始','Start with a question')}</h1>
    <p>${opts.corpus==='geo'?t('检索孟加拉国地名，追踪答案的证据链。','Explore places in Bangladesh and trace the evidence.'):t('查找英文阅读材料中的证据。','Explore English reading passages.')}</p></div>
    ${composer()}<div class="sectionlabel">${t('试试这些问题','Try a question')}</div><div class="suggestions">${questions.map((q,i)=>`<button data-example="${esc(q)}"><div>${icon(['graph','globe','shield'][i])}${opts.corpus==='geo'?titles[i]:'XQuAD'}<span class="spacer"></span>${icon('arrow')}</div>${esc(q)}</button>`).join('')}</div></div>`
}
function evidence(r:Result){
  return r.evidence.length?`<details class="proof"><summary>${t('参考证据','Evidence')} · ${r.evidence.length}</summary>${r.evidence.map((d,i)=>`<div tabindex="-1" class="doc"><b>[${i+1}]</b> ${esc(d.text)}<small>${esc(d.id)}</small></div>`).join('')}</details>`:''
}
function answer(turn:Turn,index:number){
  const r=turn.result||turn.partial,g=r?.graph,v=r?.verification
  const text=turn.error||r?.answer||(turn.only&&turn.result?t('检索完成','Retrieved'):turn.text||t('正在处理…','Working…'))
  const refs=r?.citations?.map(id=>r.evidence.findIndex(d=>d.id===id)).filter(i=>i>=0)||[]
  return `<article class="response" data-index="${index}"><div class="row">${logo}<strong>${turn.opts.mode} · ${names[+turn.opts.mode[1]]}</strong><span class="spacer"></span>
    ${v?`<span class="badge">${v.verified?t('已核验','Verified'):t('未通过','Not verified')}</span>`:''}</div>
    <div class="output ${turn.error?'error':''}">${esc(text)} ${refs.map(i=>`<button class="ref" data-ref="${i}">[${i+1}]</button>`).join('')}</div>
    ${g?`<button class="path" data-do="inspect">${icon('graph')}${esc(g.paths[0]?.nodes.map(n=>n.name).join(' → ')||g.status)} ${icon('arrow')}</button>`:''}
    ${r?evidence(r):''}
    ${v?`<details><summary>${t('校验与纠错','Verification')} · ${esc(v.reason)}</summary>
      <p>${t('重生成次数','Regenerations')} ${r?.retry_count||0} · ${t('检索轮次','Searches')} ${g?.retrieval_attempts?.length||1}</p>
      ${r?.history?.map(h=>`<p>${t('草稿','Draft')} · ${esc(h.verification.reason)} ${h.citation_repair?t('→ 已补全引用','→ citations repaired'):''}</p><blockquote>${esc(h.raw)}</blockquote>`).join('')||''}</details>`:''}
    ${g?.effective_question&&g.effective_question!==turn.q?`<p>${t('按此拼写检索','Interpreted as')} · ${esc(g.effective_question)}</p>`:''}
    <div class="row meta">${r?`${esc(r.model||'')} · ${ms(r.elapsed_s??r.retrieval_s)} ${r.usage?.eval_count!=null?' · '+r.usage.eval_count+' tokens':''}`:''}<span class="spacer"></span>
    ${r?.answer?button('copy',t('复制','Copy'),'copy'):''}${view==='chat'&&!busy()?button('retry',t('重新运行','Retry'),'retry'):''}</div></article>`
}
function messages(){
  return thread.turns.map((a,i)=>`<div class="question">${esc(a.q)}</div>${answer(a,i)}`).join('')
}
function comparison(){
  return `<h2>${t('同一问题，多种方法','Compare methods')}</h2><p>${t('选择至少两种模式，按编号依次执行。','Choose at least two modes. Runs are sequential.')}</p>
  <div class="chips">${modes.slice(0,opts.corpus==='geo'?6:3).map(m=>`<button class="pill ${selected.has(m)?'on':''}" data-mode="${m}">${m}</button>`).join('')}</div>
  ${composer()}${compare.length?`<div class="row"><h3>${esc(compare[0].q)}</h3><span class="spacer"></span><button data-do="export">↓ JSON</button></div><div class="grid">${compare.map(answer).join('')}</div>`:''}`
}
function settings(){
  page.innerHTML=`<div class="wrap"><h2>${t('系统设置','Settings')}</h2><div class="panel fields">
  ${select('theme',t('外观','Theme'),theme,['system','light','dark'],[t('跟随系统','System'),t('浅色','Light'),t('深色','Dark')])}
  ${select('model',t('本地模型','Local model'),opts.model||'',['',...models],[t('默认','Default')+' · '+model,...models])}
  ${select('corpus',t('知识库','Corpus'),opts.corpus,['geo','xquad'],['Geo · Bangladesh','XQuAD · English'])}
  ${select('algorithm',t('图搜索','Search'),opts.algorithm,['astar','bfs','dijkstra'],['A*','BFS','Dijkstra'])}
  ${select('budget',t('搜索预算','Search budget'),String(opts.budget),['3','8','16','32','64','128'])}
  ${select('k','Top-K',String(opts.k),Array.from({length:10},(_,i)=>String(i+1)))}
  ${select('encoder',t('编码器','Encoder'),opts.encoder,['concept','e5'],['Concept','E5 · '+t('需另装权重','Optional weights')])}
  ${select('aliases',t('双语别名','Bilingual aliases'),String(opts.aliases),['true','false'],[t('开启','On'),t('关闭','Off')])}
  </div><p>${t('设置自动保存。最近 30 个会话仅保存在当前浏览器。每个问题独立检索。','Saved automatically. Up to 30 chats stay in this browser. Each question is independent.')}</p>
  <div class="row"><a href="/docs" target="_blank">FastAPI ↗</a><span class="spacer"></span><button data-do="clear">${t('清空历史记录','Clear history')}</button></div></div>`
}
function render(){
  cleanup?.(); cleanup=undefined
  shell()
  if(view==='chat')page.innerHTML=thread.turns.length?`<div class="wrap conversation"><div id="messages">${messages()}</div>${composer()}</div>`:hero()
  if(view==='compare') page.innerHTML=`<div class="wrap">${comparison()}</div>`
  if(view==='settings')settings()
  if(view==='graph') cleanup=drawGraph(page,focused?.result?.graph||focused?.partial?.graph,focused?.q||examples[0],t)
  if(view==='chart') cleanup=charts(page,t)
  if(view==='chat'&&thread.turns.length) page.scrollTop=page.scrollHeight
}
function persist(){
  if(!thread.turns.length)return
  const at=threads.indexOf(thread)
  if(at>=0)threads.splice(at,1)
  threads.unshift(thread);threads.splice(30);save('history',threads)
}
async function send(q:string,config:Options=opts,retrieval=only){
  if(active){active.abort();return}
  q=q.trim()
  if(!q)return
  const multiple=view==='compare'
  config={...config}
  const chosen=multiple?modes.filter(m=>selected.has(m)&&(opts.corpus==='geo'||m<'M3')):[config.mode]
  if(multiple&&chosen.length<2){toast(t('请至少选择两种模式','Choose two or more'));return}
  if(multiple)compare=[]
  if(!thread.id)thread.id=crypto.randomUUID()
  const controller=active=new AbortController()
  draft=''
  try{
    for(const mode of chosen){
      const turn:Turn={q,opts:{...config,mode},only:retrieval}
      if(multiple)compare.push(turn);else thread.turns.push(turn)
      render()
      try{
        turn.result=await ask(q,turn.opts,retrieval,controller.signal,e=>{
          if('retrieval' in e)turn.partial=e.retrieval
          if('token' in e)turn.text=(turn.text||'')+e.token
          const outputs=page.querySelectorAll('.output')
          if(turn.text&&outputs.length)outputs[outputs.length-1].textContent=turn.text
        })
        delete turn.partial;delete turn.text
      }catch(error){
        turn.error=controller.signal.aborted?t('已停止','Stopped'):String(error)
      }
      if(turn.result?.graph||turn.partial?.graph)focused=turn
      if(controller.signal.aborted)break
    }
  }finally{
    active=undefined
    if(!multiple)persist()
    render()
  }
}
function download(value:unknown){
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([JSON.stringify(value,null,2)],{type:'application/json'}))
  a.download='graphbridge-compare.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
function fresh(){thread={id:'',turns:[]};draft='';focused=undefined;view='chat'}
document.addEventListener('click',async event=>{
  const target=event.target as HTMLElement
  const b=target.closest<HTMLElement>('button,#shade')
  if(!b)return
  const d=b.dataset,action=d.do||''
  if(action==='menu'||b.id==='shade'){document.body.classList.toggle('toggle');return}
  if(b.classList.contains('send')||!Object.keys(d).length)return
  if(busy()){toast(t('请先停止当前任务','Stop the active run first'));return}
  if(matchMedia('(max-width:780px)').matches)document.body.classList.remove('toggle')
  const card=b.closest<HTMLElement>('article')
  const item=(view==='compare'?compare:thread.turns)[Number(card?.dataset.index)]
  if(d.ref!=null&&card){
    const proof=card.querySelector('details')!
    proof.open=true;card.querySelectorAll<HTMLElement>('.doc')[Number(d.ref)]?.focus();return
  }
  if(d.example){draft=d.example;render();el('#question').focus();return}
  if(d.mode){const m=d.mode as Mode;if(selected.has(m))selected.delete(m);else selected.add(m)}
  if(d.view)view=d.view
  if(d.id){thread=threads.find(x=>x.id===d.id)!;view='chat';draft='';focused=[...thread.turns].reverse().find(a=>!!(a.result?.graph||a.partial?.graph))}
  if(action==='new')fresh()
  if(action==='only')only=!only
  if(action==='inspect'){focused=item;view='graph'}
  if(action==='export'){download(compare);return}
  if(action==='copy'){
    try{await navigator.clipboard.writeText(item.result!.answer!);toast(t('已复制','Copied'))}catch{toast(t('无法访问剪贴板','Clipboard unavailable'))}
    return
  }
  if(action==='retry'){await send(item.q,item.opts,item.only);return}
  if(action==='health'){await health();toast(online?t('模型已就绪','Model ready'):t('Ollama 不可用，仍可仅检索','Ollama unavailable. Retrieval still works.'));return}
  if(action==='theme'){theme=document.documentElement.dataset.theme==='dark'?'light':'dark';save('theme',theme)}
  if(action==='lang'){en=!en;save('en',en)}
  if(action.startsWith('del:')||action==='clear'){
    if(!confirm(t('确认删除本地记录？','Delete local history?')))return
    const id=action.slice(4)
    if(action==='clear')threads.length=0
    else threads.splice(threads.findIndex(x=>x.id===id),1)
    if(thread.id===id||action==='clear')fresh()
    save('history',threads)
  }
  render()
})
page.addEventListener('input',e=>{
  const a=e.target as HTMLTextAreaElement
  if(a.id==='question'){draft=a.value;a.style.height='auto';a.style.height=Math.min(a.scrollHeight,165)+'px'}
})
page.addEventListener('change',e=>{
  const a=e.target as HTMLSelectElement,k=a.dataset.field,v=a.value
  if(!k)return
  if(busy()){a.value=opts.mode;return}
  if(k==='theme'){theme=v;save('theme',theme)}
  else Object.assign(opts,{[k]:k==='budget'||k==='k'?Number(v):k==='aliases'?v==='true':v||null})
  if(opts.corpus==='xquad'&&opts.mode>='M3')opts.mode='M2'
  save('config',opts);render()
  if(k==='model')void health()
})
page.addEventListener('submit',e=>{if((e.target as HTMLElement).id==='composer'){e.preventDefault();void send(draft)}})
page.addEventListener('keydown',e=>{
  if((e.target as HTMLElement).id==='question'&&e.key==='Enter'&&!e.shiftKey&&!e.isComposing){
    e.preventDefault();if(!busy())void send(draft)
  }
})
matchMedia('(prefers-color-scheme:dark)').addEventListener('change',()=>{if(theme==='system')shell()})
render();void health()
