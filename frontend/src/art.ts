const paths:Record<string,string>={
 chat:'M20 11a8 8 0 0 1-8 8H5l-3 2 1-6A9 9 0 1 1 20 11Z M7 10h9m-9 4h6',
 graph:'M10 5a2 2 0 1 0 4 0a2 2 0 1 0-4 0 M2 18a3 3 0 1 0 6 0a3 3 0 1 0-6 0 M16 18a3 3 0 1 0 6 0a3 3 0 1 0-6 0 M6 15l5-8m2 0 5 8m-10 3h8',
 compare:'M12 3v18M3 6h6v12H3zM15 6h6v12h-6z',
 chart:'M4 3v17h17M9 15v-4m5 4V5m5 10V8',
 settings:'M3 6h4m4 0h10M3 18h10m4 0h4M3 12h10m4 0h4 M7 6a2 2 0 1 0 4 0a2 2 0 1 0-4 0 M13 12a2 2 0 1 0 4 0a2 2 0 1 0-4 0 M13 18a2 2 0 1 0 4 0a2 2 0 1 0-4 0',
 menu:'M3 4h18v16H3zM9 4v16', plus:'M12 5v14M5 12h14', send:'M12 20V4m-7 7 7-7 7 7',
 arrow:'M5 19 19 5M6 5h13v13',stop:'M6 6h12v12H6z', globe:'M2 12a10 10 0 1 0 20 0a10 10 0 1 0-20 0M2 12h20M12 2C6 6 6 18 12 22C18 18 18 6 12 2',
 copy:'M8 8h12v13H8zM15 5V3H4v13h1',retry:'M3 10a9 9 0 1 1 2 8M3 4v6h6',
 moon:'M20 15A9 9 0 0 1 9 3a9 9 0 1 0 11 12Z',close:'M6 6l12 12M6 18 18 6',
 sun:'M7 12a5 5 0 1 0 10 0a5 5 0 1 0-10 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1',
 shield:'M12 2 3 6v5q0 7 9 11 9-4 9-11V6zM8 12l3 3 5-6',
 box:'M3 7 12 2l9 5v10l-9 5-9-5zM3 7l9 5 9-5m-9 5v10',clock:'M2 12a10 10 0 1 0 20 0a10 10 0 1 0-20 0M12 6v6l4 2'
}
export const icon=(k:string)=>'<svg aria-hidden="true" class="icon" viewBox="0 0 24 24"><path d="'+paths[k]+'"/></svg>'
export const logo='<svg viewBox="0 0 36 36" width="34" height="34" aria-hidden="true"><rect width="36" height="36" rx="18" fill="#3964FE"/><path d="M7 23 14 12l8 12 7-12M7 23Q18 6 29 12" fill="none" stroke="#dbe6ff" stroke-width="1.7"/>'+[[7,23],[14,12],[22,24],[29,12]].map(([x,y])=>'<circle fill="white" cx="'+x+'" cy="'+y+'" r="2.6"/>').join('')+'</svg>'
export function landscape(){
  let svg='<svg class="land" aria-hidden="true" viewBox="0 0 480 176"><defs><linearGradient id="ink"><stop stop-color="#3964FE" stop-opacity="0"/><stop offset=".52" stop-color="#3964FE"/><stop offset=".9" stop-color="#3964FE"/><stop offset="1" stop-color="#3964FE" stop-opacity="0"/></linearGradient></defs>'
  for(let i=0;i<35;i++){
    svg+='<path d="M0 '+(98+i*1.3)+' C110 '+(14+3.2*i)+' 161 '+(206-i*2.2)+' 270 '+(92+i*1.75)+' S403 '+(29+3.8*i)+' 480 '+(70+2*i)+'" fill="none" stroke="url(#ink)" opacity=".42" stroke-width=".75"/>'
  }
  const dots=[[90,96],[177,62],[246,112],[327,32],[407,71]]
  svg+='<path d="M90 96 177 62 246 112 327 32 407 71" fill="none" stroke="currentColor" stroke-width="1.6"/>'
  for(const [x,y] of dots)svg+='<circle cx="'+x+'" cy="'+y+'" r="10" fill="currentColor" opacity=".1"/><circle cx="'+x+'" cy="'+y+'" r="4.5" fill="currentColor" stroke="var(--card)" stroke-width="2"/>'
  return svg+'</svg>'
}
