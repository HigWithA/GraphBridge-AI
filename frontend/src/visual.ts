import {ask,checked,esc,type Graph,type NodeInfo} from './api.js'
type T=(cn:string,en:string)=>string
type Edge={source:NodeInfo;target:NodeInfo;doc:string}
function save(text:string,name:string,type:string){
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([text],{type}));a.download=name;a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
const key=(n:NodeInfo)=>n.type+'|'+n.name
export function drawGraph(page:HTMLElement,initial:Graph|undefined,q:string,t:T){
  let g=initial, step=0,timer=0,zoom=1,neighbors:Edge[]|undefined,version=0
  const abort=new AbortController()
  page.innerHTML=`<div class="wrap"><h2>${t('推理路径','Reasoning')}</h2><p>${esc(q)}</p>
    <form class="row" id="entity"><input aria-label="Entity" placeholder="${t('搜索地名，如 Kulaura','Find a place, e.g. Kulaura')}" required maxlength="120"><button class="primary">${t('查邻居','Neighbors')}</button></form>
    <div class="panel visual"><div class="row controls">
    <button id="back">◀</button><button id="play"></button><button id="next">▶</button>
    <button id="reset">↺</button><select id="speed" aria-label="Speed"><option>0.5</option><option selected>1</option><option>2</option><option>4</option></select>×
    <span class="spacer"></span><button id="minus">−</button><button id="plus">＋</button><button id="full">⛶</button><button id="svg">↓ SVG</button></div>
    <div id="canvas"></div><div id="stats"></div><div id="selection"></div></div>
    <button id="return">↩ ${t('返回搜索轨迹','Search trace')}</button></div>`
  const get=(id:string)=>page.querySelector<HTMLElement>('#'+id)!
  const positions=new Map<string,[number,number]>()
  function stop(){clearInterval(timer);timer=0}
  function draw(){
    if(abort.signal.aborted)return
    const canvas=get('canvas'),nodes=new Map<string,NodeInfo>(),edges:Edge[]=[]
    const trace=g?.trace.slice(0,step)||[],last=trace.at(-1)
    const done=step===g?.trace.length
    const chosen=new Set<string>()
    function add(n:NodeInfo){nodes.set(key(n),n)}
    function link(e:Edge){
      add(e.source);add(e.target)
      if(!edges.some(a=>a.doc===e.doc))edges.push(e)
    }
    if(neighbors)neighbors.forEach(link)
    else if(g){
      const parent=new Map<string,NodeInfo>()
      for(const item of trace){
        add(item.node)
        if(item.node.type==='upazila')parent.set(item.root,item.node)
        const from=item.node.type==='upazila'?{type:'union',name:item.root}:parent.get(item.root)
        if(item.via&&from) link({source:from,target:item.node,doc:item.via})
      }
      if(done)for(const p of g.paths)p.nodes.forEach((n,i)=>{
        chosen.add(key(n))
        if(i)link({source:p.nodes[i-1],target:n,doc:p.evidence_ids[i-1]})
      })
    }
    const counts=[0,0,0]
    const coords=new Map<string,[number,number]>()
    for(const [id,n] of nodes){
      const col=['union','upazila','district'].indexOf(n.type)
      const row=counts[col]++
      coords.set(id,positions.get(id)||[120+col*270,62+row*83])
    }
    const height=Math.max(292,Math.max(...counts)*83+46)
    const xy=(n:NodeInfo)=>coords.get(key(n))!
    let art=`<svg xmlns="http://www.w3.org/2000/svg" width="${780*zoom}" height="${height*zoom}" viewBox="0 0 780 ${height}" font-family="system-ui"><defs><marker id="tip" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto"><path d="M0 0L6 3L0 6Z" fill="#58ac97"/></marker></defs>`
    for(const e of edges){
      const [x,y]=xy(e.source),[u,v]=xy(e.target)
      art+=`<path d="M${x+97} ${y} C${x+140} ${y} ${u-140} ${v} ${u-99} ${v}" fill="none" stroke="#58ac97" stroke-width="2" marker-end="url(#tip)"><title>${esc(e.doc)}</title></path>`
    }
    for(const [id,n] of nodes){
      const [x,y]=xy(n),active=chosen.has(id)||(!neighbors&&last&&key(last.node)===id)
      art+=`<g data-node="${esc(id)}" transform="translate(${x},${y})" style="cursor:grab" tabindex="0"><rect x="-96" y="-29" width="192" height="58" rx="14" fill="${active?'#087968':'#e6f3ee'}" stroke="#77b8a8"/><text text-anchor="middle" fill="${active?'white':'#115246'}"><tspan font-size="10" letter-spacing="1.5" x="0" y="-7">${esc(n.type.toUpperCase())}</tspan><tspan font-size="${Math.min(14,168/n.name.length)}" font-weight="600" x="0" y="14">${esc(n.name)}</tspan></text></g>`
    }
    canvas.innerHTML=nodes.size?art+'</svg>':`<p>${t('没有可展示的节点','No nodes to show')}</p>`
    get('play').textContent=timer?t('暂停','Pause'):t('播放','Play')
    for(const id of ['play','next','back','reset','speed'])(get(id) as HTMLButtonElement).disabled=!!neighbors||!g?.trace.length
    get('stats').textContent=neighbors? t('基础图谱 · 最多展示 12 条邻接关系','Base graph · up to 12 matches'):
      g?`${g.algorithm.toUpperCase()} · ${step}/${g.trace.length} · ${g.status} · ${t('总展开','Expanded')} ${g.expanded} · ${g.search_ms.toFixed(2)} ms`:'…'
    get('selection').textContent=last&&!neighbors?`${last.node.name}   g = ${last.g.toFixed(2)}   h = ${last.h.toFixed(2)}   ${t('优先级','Priority')} = ${last.priority.toFixed(2)}`:''
    canvas.querySelectorAll<SVGGElement>('g[data-node]').forEach(group=>{
      const id=group.dataset.node!
      const pick=()=>get('selection').textContent=id.split('|').join(' · ')+' · '+edges.filter(e=>[key(e.source),key(e.target)].includes(id)).map(e=>e.doc).join(', ')
      group.onfocus=pick
      group.onpointerdown=e=>{
        stop();pick();group.setPointerCapture(e.pointerId)
        const [x,y]=coords.get(id)!
        group.onpointermove=a=>{
          const pos:[number,number]=[Math.max(98,Math.min(682,x+(a.clientX-e.clientX)/zoom)),Math.max(30,Math.min(height-30,y+(a.clientY-e.clientY)/zoom))]
          positions.set(id,pos);group.setAttribute('transform','translate('+pos+')')
        }
        group.onlostpointercapture=()=>{group.onpointermove=null;draw();pick()}
      }
    })
  }
  function move(n:number){stop();step=Math.min(g?.trace.length||0,Math.max(1,n));draw()}
  get('play').onclick=()=>{
    if(timer){stop();draw();return}
    if(step===g?.trace.length)step=0
    timer=window.setInterval(()=>{
      if(++step>=(g?.trace.length||0))stop()
      draw()
    },900/Number((get('speed') as HTMLSelectElement).value))
    draw()
  }
  get('next').onclick=()=>move(step+1);get('back').onclick=()=>move(step-1)
  get('reset').onclick=()=>{positions.clear();zoom=1;move(1)}
  get('full').onclick=()=>page.querySelector('.visual')!.classList.toggle('fullscreen')
  function scale(delta:number){zoom=Math.min(2,Math.max(.45,zoom+delta));draw()}
  get('minus').onclick=()=>scale(-.15);get('plus').onclick=()=>scale(.15)
  get('canvas').onwheel=e=>{if(e.ctrlKey||e.metaKey){e.preventDefault();scale(e.deltaY>0?-.1:.1)}}
  get('svg').onclick=()=>{const svg=get('canvas').querySelector('svg');if(svg)save(svg.outerHTML,'graph.svg','image/svg+xml')}
  async function show(){
    const request=++version
    stop();neighbors=undefined;positions.clear()
    try{
      if(!g)g=(await ask(q,{mode:'M5',corpus:'geo',algorithm:'astar',aliases:true,encoder:'concept',model:null,budget:32,k:5},true,abort.signal,()=>{})).graph
      if(request===version)move(g?.trace.length||0)
    }catch(e){if(!abort.signal.aborted)get('stats').textContent=String(e)}
  }
  get('return').onclick=()=>void show()
  get('entity').onsubmit=async e=>{
    e.preventDefault();stop()
    const request=++version
    try{
      const data=await(await checked(await fetch('/api/graph/entity?q='+encodeURIComponent(get('entity').querySelector('input')!.value),{signal:abort.signal}))).json()
      if(version===request){neighbors=data.edges;positions.clear();draw()}
    }catch(e){if(!abort.signal.aborted)get('stats').textContent=String(e)}
  }
  void show()
  return ()=>{stop();abort.abort()}
}

type Measure={value:number;n:number}
type Metrics=Record<string,Measure>
type Data={baseline:Record<string,{overall:Metrics}>;graph:{methods:Record<string,{expanded:number}>};learning:{shots:Record<string,{mean:number}>};ablation:Record<string,Metrics>;smoke:{stats:Metrics}}
export function charts(page:HTMLElement,t:T){
  const signal=new AbortController()
  page.innerHTML=`<div class="wrap"><div class="row"><h2>${t('实验分析','Experiments')}</h2><span class="spacer"></span><button id="export">↓ JSON</button></div><p>${t('开发集 · 100 题，85 道可答，45 道可答两跳题。检索指标不代表生成准确率。','Dev · 100 prompts, 85 answerable, 45 answerable two-hop. Retrieval metrics do not measure answer accuracy.')}</p><div class="grid" id="plots">…</div></div>`
  const plots=page.querySelector('#plots')!
  fetch('/api/experiments',{signal:signal.signal}).then(checked).then(r=>r.json()).then((d:Data)=>{
    if(signal.signal.aborted)return
    page.querySelector<HTMLButtonElement>('#export')!.onclick=()=>save(JSON.stringify(d,null,2),'experiments.json','application/json')
    const diagrams:string[]=[]
    function bars(title:string,rows:[string,number][],max=1,unit='%'){
      const n=diagrams.length
      diagrams.push(`<svg xmlns="http://www.w3.org/2000/svg" width="640" height="${88+rows.length*38}" font-family="system-ui" fill="#173832"><rect width="100%" height="100%" fill="white"/><text x="20" y="30" font-size="18">${esc(title)}</text>${rows.map(([label,value],i)=>`<g transform="translate(20,${65+38*i})"><text>${esc(label)}</text><rect x="150" y="-12" width="350" height="12" fill="#edf4f1"/><rect x="150" y="-12" width="${350*value/max}" height="12" fill="#087565"/><text x="520">${(unit==='%'?value*100:value).toFixed(2)}${unit}</text></g>`).join('')}<text x="20" y="${70+38*rows.length}" font-size="12">GraphBridge AI · v0.6.0 · ${n===4?'Dev variants':'Development set'}</text></svg>`)
      return `<section class="panel"><div class="row"><h3>${title}</h3><span class="spacer"></span><button class="plot-save" data-save="${n}">↓ SVG</button></div>${rows.map(([name,n])=>`<div class="metric" title="${esc(name)} · ${n}"><span>${esc(name)}</span><meter min="0" max="${max}" value="${n}"></meter><b>${(unit==='%'?n*100:n).toFixed(2)}${unit}</b></div>`).join('')}</section>`
    }
    const models=['M1','M2','M3','M4','M5']
    const metric=(m:string)=>m==='M1'?d.baseline.M1.overall:d.ablation[m]
    plots.innerHTML=bars('Recall@5',models.map(m=>[m,metric(m)['recall@5'].value]))+
      bars(t('完整证据链 @5','Complete chain @5'),models.map(m=>[m,metric(m)['chain@5'].value]))+
      bars(t('每题平均展开节点','Mean expanded nodes'),['bfs','dijkstra','type_only','astar'].map(n=>[n,d.graph.methods[n+'-32'].expanded]),5,'')+
      bars(t('起点首位命中率','Entry point top-1'),Object.entries(d.learning.shots).map(([s,m])=>[s+'-shot',m.mean]))+
      bars(t('M5 压力测试 · 每组 10 题','M5 stress test · 10 each'),['typo','alias_gap','near_name','branch','relation','conflict','incomplete'].map(n=>[n,d.ablation['stress/'+n+'/M5'].resolved.value]))+
      bars(t('消融实验 · 完整链 @5','Ablation · chain @5'),['M5','no_calibration','no_contrastive','no_traversal'].map(n=>[n,d.ablation[n]['chain@5'].value]))+
      `<p>${t('CPU 直连生成试跑 · 仅 4 道训练样例，平均耗时','CPU smoke run · just 4 training examples, mean time')} ${d.smoke.stats.latency_s.value.toFixed(2)} s</p>`
    plots.querySelectorAll<HTMLButtonElement>('.plot-save').forEach(b=>b.onclick=()=>{
      const index=Number(b.dataset.save)
      save(diagrams[index],'graphbridge-'+index+'.svg','image/svg+xml')
    })
  }).catch(e=>plots.textContent=String(e))
  return ()=>signal.abort()
}
