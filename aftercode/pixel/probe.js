async ({phase, rules, target}) => {
  const root = document.documentElement, W = root.clientWidth, H = innerHeight;
  const controls = 'button,input,select,textarea,a[href],[role=button],[role=link],[role=menuitem],[tabindex]';
  const panels = 'dialog[open],[role=dialog],[role=menu],[role=listbox],[popover]:popover-open';
  const modal = document.querySelector(':modal,[aria-modal=true]:not([hidden])');
  const style = e => getComputedStyle(e);
  const rect = e => e.getBoundingClientRect();
  const visible = e => e && e.checkVisibility({visibilityProperty:true,opacityProperty:true}) && rect(e).width > 1 && rect(e).height > 1;
  const path = e => {
    const parts = [];
    for (;e && parts.length<10;e=e.parentElement) {
      if (/^[a-zA-Z][\w-]{0,47}$/.test(e.id) && document.getElementById(e.id)===e) {
        parts.unshift('#'+e.id);break;
      }
      parts.unshift(e.localName+':nth-child('+(e.parentElement ? Array.prototype.indexOf.call(e.parentElement.children,e)+1:1)+')');
    }
    return parts.join(' > ');
  };
  const rows = [], notes = [];
  function add(code,e,observed,bounds) {
    const r = bounds || (e===root ? {x:0,y:0,width:W,height:H} : rect(e));
    if(rows.length<80) rows.push({code,locator:path(e),observed,box:[r.x,r.y,r.width,r.height].map(Math.round)});
    else if(!notes.includes('Finding limit reached')) notes.push('Finding limit reached');
  }
  if (phase==='focus') {
    const e=document.activeElement;
    if(!e || e===document.body || !visible(e))return {rows,focus:null};
    const s=style(e);
    if(e.matches(':focus-visible') && (s.outlineStyle==='none'||parseFloat(s.outlineWidth)===0||s.outlineColor==='rgba(0, 0, 0, 0)') && s.boxShadow==='none')
      add('focus',e,'Tab focus • outline '+s.outlineStyle+' '+s.outlineWidth+' • no shadow');
    return {rows,focus:path(e)};
  }
  if(phase==='contract'){
    const e=Array.from(document.querySelectorAll('[id],[data-testid]')).find(el=>el.id===target||el.dataset.testid===target);
    if(e)add('text',e,'Visible text differs from the approved value');
    return rows;
  }
  if(phase==='axe'){
    const result=await window.axe.run(document,{runOnly:{type:'rule',values:rules},resultTypes:['violations','incomplete'],elementRef:true});
    for(const v of result.violations)for(const n of v.nodes){
      const e=n.element;
      if(!e || !(e instanceof Element)){notes.push(v.id+' • element unavailable');continue}
      const data=n.any[0]?.data;
      const metric=v.id==='color-contrast' && data?.contrastRatio ? ' • '+data.contrastRatio+':1 vs '+data.expectedContrastRatio:'';
      add(v.id,e===document.head?root:e,'axe '+window.axe.version+' • '+v.id+metric);
    }
    return {rows,notes,review:result.incomplete.map(v=>v.id+' • '+v.nodes.length+' uncertain')};
  }
  if(phase==='motion'){
    for(const a of document.getAnimations().slice(0,100)){
      const e=a.effect?.target, t=a.effect?.getComputedTiming();
      if(e instanceof Element && visible(e) && a.playState==='running' && t.duration>=500 && t.iterations>1 &&
        a.effect.getKeyframes().some(k=>k.transform || k.translate || k.rotate || k.scale))
        add('motion',e,'Reduced motion requested • transform repeats every '+Math.round(t.duration)+' ms');
    }
    return rows;
  }
  if(phase==='shift'){
    const entries=await new Promise(resolve=>{
      const list=[],observer=new PerformanceObserver(l=>list.push(...l.getEntries()));
      observer.observe({type:'layout-shift',buffered:true});
      setTimeout(()=>{observer.disconnect();resolve(list)},250);
    });
    for(const l of entries.filter(x=>!x.hadRecentInput && x.value>=.01).slice(-5)){
      const e=l.sources?.[0]?.node;
      if(e instanceof Element && visible(e))add('shift',e,'Layout shift '+l.value.toFixed(3)+' • no recent input');
    }
    return rows;
  }
  if(root.scrollWidth>W+1)add('width',root,root.scrollWidth+' px document / '+W+' px viewport',{x:W-10,y:0,width:10,height:H});
  const all=document.querySelectorAll('body *');
  if(all.length>3000)notes.push('DOM sample limited to 3000 elements');
  const states=[];
  for(const e of Array.from(all).slice(0,3000)){
    if(!visible(e)||e.closest('[hidden],[inert],[aria-hidden=true]')||(visible(modal)&&!modal.contains(e)))continue;
    const r=rect(e), s=style(e), panel=e.matches(panels);
    const interactive=e.matches(controls) && !e.matches(':disabled,[aria-disabled=true]');
    const fixed=['fixed','sticky'].includes(s.position);
    if(!fixed&&!panel&&(r.bottom<=0||r.top>=H))continue;
    const dims=Math.round(r.width)+' × '+Math.round(r.height)+' px';
    if(e.matches('[aria-busy=true],[role=progressbar],[role=status],[role=alert],[data-state=empty],[data-state=error],[data-state=loading]')){
      const kind=e.matches('[aria-busy=true],[role=progressbar],[data-state=loading]')?'Loading':e.matches('[role=alert],[data-state=error]')?'Alert or error':e.matches('[data-state=empty]')||/^(no \w+|empty|nothing )/i.test(e.innerText?.trim())?'Empty':'Status';
      if(states.length<12)states.push(kind+' • '+path(e));
    }
    const cutX=/hidden|clip/.test(s.overflowX)&&e.scrollWidth>e.clientWidth+2;
    const cutY=/hidden|clip/.test(s.overflowY)&&e.scrollHeight>e.clientHeight+2;
    if((cutX||cutY)&&!e.title && e.clientWidth && !e.matches('input,textarea,select,svg') && !e.closest('[role=region][aria-roledescription=carousel]')){
      const text=!e.childElementCount && e.textContent.trim();
      if(text || panel || e.querySelector(controls))
        add(panel?'panel':text?'truncate':'container',e,e.scrollWidth+' × '+e.scrollHeight+' px contents / '+e.clientWidth+' × '+e.clientHeight+' px available');
    }
    if(!interactive&&!panel)continue;
    let scroll=false,clip=false;
    for(let p=e.parentElement;p&&p!==root;p=p.parentElement){
      const a=style(p), b=rect(p);
      if(/auto|scroll/.test(a.overflowX)&&p.scrollWidth>p.clientWidth)scroll=true;
      if((/hidden|clip/.test(a.overflowX)&&(r.left<b.left-2||r.right>b.right+2))||
        (/hidden|clip/.test(a.overflowY)&&(r.top<b.top-2||r.bottom>b.bottom+2)))clip=true;
    }
    if(scroll || e.closest('[aria-roledescription=carousel]'))continue;
    const outside=r.left< -2||r.right>W+2||((fixed||panel)&&(r.top< -2||r.bottom>H+2));
    if(clip||outside)add(panel?'panel':clip?'clip':'edge',e,dims+' at ('+Math.round(r.left)+', '+Math.round(r.top)+') '+(clip?'outside clipping ancestor':'outside viewport'));
    if(!interactive)continue;
    if(navigator.maxTouchPoints && Math.min(r.width,r.height)<24 && s.display!=='inline')add('touch',e,dims+' touch area');
    if(e.matches('[role=button],[role=link]') && e.tabIndex<0 && !e.closest('[role=toolbar],[role=menu],[role=tablist]'))add('tab',e,'Tab index '+e.tabIndex);
    if(W<=820 && e.matches('[aria-expanded=true][aria-controls]')&&!visible(document.getElementById(e.getAttribute('aria-controls'))))
      add('nav',e,'Expanded control • associated panel absent or hidden');
    const hit=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);
    if(!hit||e.contains(hit)||hit.contains(e)||s.pointerEvents==='none'||hit.closest(panels)||hit.closest('label')?.control===e)continue;
    let code=hit.closest(controls)?'overlap':'overlay';
    for(let p=hit;p&&!p.contains(e);p=p.parentElement){
      if(['fixed','sticky'].includes(style(p).position)){code='fixed';break}
    }
    add(code,e,'Centre hit '+path(hit)+' over '+dims);
  }
  return {rows,states,notes};
}
