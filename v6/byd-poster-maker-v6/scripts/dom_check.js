// Executed by the host against a static document. No model code is run.
async ({origin}) => {
  const root = document.querySelector('[data-canvas]');
  const base = root.getBoundingClientRect();
  const rect = r => [r.x-base.x,r.y-base.y,r.width,r.height];
  const issues = [];
  const error = (code,where='',detail='') => {
    if (issues.length < 24) issues.push({code,where,detail});
  };
  // Only browser-resolved object positions in the supported subset are projected.
  // An unsupported offset must not silently get the default centering.
  const contentBox = (el,s,[x,y,w,h]) => {
    const edge = k => parseFloat(s['border'+k+'Width']) + parseFloat(s['padding'+k]);
    for(let n=el;n;n=n.parentElement){
      const c=getComputedStyle(n);
      if([c.transform,c.scale,c.rotate,c.translate].some(t=>t!=='none'))return null;
    }
    return [x+edge('Left'),y+edge('Top'),w-edge('Left')-edge('Right'),h-edge('Top')-edge('Bottom')];
  };
  const group = e => e.closest('[data-group]')?.dataset.group || '';
  const facts = [], slots = [], chars = [], lines = [];
  let unbound = false;
  for (const m of document.querySelectorAll('[data-fact],[data-slot]')) {
    if (!root.contains(m)) error('OUTSIDE_CANVAS',m.dataset.fact || m.dataset.slot);
  }
  for (const f of document.querySelectorAll('[data-fact]')) {
    if (f.parentElement?.closest('[data-fact]')) error('FACT_NESTED',f.dataset.fact);
    facts.push({id:f.dataset.fact,group:group(f),text:f.textContent});
  }
  const parents = new WeakMap();
  function visibility(el) {
    if (parents.has(el)) return parents.get(el);
    const cs=getComputedStyle(el);
    const inherited=el.parentElement ? visibility(el.parentElement) :
      {box:[0,0,base.width,base.height],alpha:1};
    const [x,y,w,h] = rect(el.getBoundingClientRect()), box=inherited.box.slice();
    if (['hidden','clip','scroll','auto'].includes(cs.overflowX)) {
      box[0]=Math.max(box[0],x); box[2]=Math.min(box[2],x+w);
    }
    if (['hidden','clip','scroll','auto'].includes(cs.overflowY)) {
      box[1]=Math.max(box[1],y); box[3]=Math.min(box[3],y+h);
    }
    const alpha = (cs.display==='none'||cs.visibility!=='visible'||cs.contentVisibility==='hidden')
      ? 0 : inherited.alpha * Number(cs.opacity);
    const value={box,alpha,cs};
    parents.set(el,value);
    return value;
  }
  const tw=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
  const range=document.createRange();
  let text;
  while ((text=tw.nextNode())) {
    const el=text.parentElement;
    if (!text.nodeValue.trim() || el.matches('style')) continue;
    const f=el.closest('[data-fact]');
    if (!f) {unbound=true;continue;}
    const key=f.dataset.fact;
    const {alpha,box,cs}=visibility(el);
    if (alpha<.12 || parseFloat(cs.fontSize)<1) {
      error('TEXT_HIDDEN',key);continue;
    }
    range.selectNodeContents(text);
    let lineBoxes=Array.from(range.getClientRects()).map(rect).filter(r=>r[2]>0 && r[3]>0);
    if (!lineBoxes.length) {error('TEXT_HIDDEN',key);continue;}
    for (const [x,y,w,h] of lineBoxes) {
      // Ink is usually smaller than font line metrics. Only reject clear cuts.
      if (x<box[0]-1.5 || x+w>box[2]+1.5 ||
          y<box[1]-.16*h-1 || y+h>box[3]+.16*h+1) {
        error('TEXT_CLIPPED',key,[x,y,w,h].map(Math.round).join(','));
      }
      lines.push({key,x,y,w,h});
    }
    let i=0;
    for (const glyph of text.nodeValue) {
      const start=i; i+=glyph.length;
      if (/^\s$/u.test(glyph)) continue;
      if (chars.length>=6000) {error('TEXT_LIMIT');break;}
      range.setStart(text,start); range.setEnd(text,i);
      const b=rect(range.getBoundingClientRect());
      if (!(b[2]>.05 && b[3]>.05)) error('TEXT_HIDDEN',key);
      else chars.push({key,b,offset:chars.length,important:/[\p{L}\p{N}]/u.test(glyph)});
    }
  }
  const paintedKeys=new Set(chars.map(c=>c.key));
  for(const f of facts) if(!paintedKeys.has(f.id)) error('NO_TEXT_GLYPHS',f.id);
  // Ignore ornamental boxes, only compare measured text fragments.
  if (lines.length>2000) error('TEXT_LIMIT');
  else for (const [i,a] of lines.entries()) for(let j=i+1;j<lines.length;j++){
    const b=lines[j];
    const dx=Math.min(a.x+a.w,b.x+b.w)-Math.max(a.x,b.x);
    const dy=Math.min(a.y+a.h,b.y+b.h)-Math.max(a.y,b.y);
    if (dx>Math.max(3,Math.min(a.w,b.w)*.16) && dy>.55*Math.min(a.h,b.h)) {
      error('TEXT_COLLISION',a.key,b.key);
    }
  }
  const loaded = new Set();
  for (const el of document.querySelectorAll('body,body *')) {
    const style=getComputedStyle(el);
    const slot=el.dataset.slot;
    const refs = [];
    const isImage=el.matches('img');
    if (isImage) {
      if (!el.complete || !el.naturalWidth) error('BROKEN_IMAGE',slot);
      refs.push(el.currentSrc || el.src);
    }
    for(const s of [style,getComputedStyle(el,'::before'),getComputedStyle(el,'::after')]) {
      for (const val of [s.backgroundImage,s.maskImage,s.listStyleImage,s.content]) {
        for (const hit of val.matchAll(/url\("([^"]+)"\)/g)) {
          if (hit[1].startsWith('#')) continue;
          if (s!==style || val!==style.backgroundImage) error('USE_REGISTERED_LAYER',slot);
          refs.push(hit[1]);
        }
      }
    }
    if(!slot && !refs.length) continue;
    if (!slot || refs.length!==1 || !refs[0].startsWith(origin)) {
      error('ASSET_BINDING',slot);continue;
    }
    loaded.add(refs[0]);
    const b=rect(el.getBoundingClientRect());
    const [x,y,w,h]=b, {box,alpha}=visibility(el);
    if (alpha<.12 || w<1 || h<1 || Math.min(x+w,box[2])<=Math.max(box[0],x) ||
        Math.min(y+h,box[3])<=Math.max(box[1],y)) error('ASSET_HIDDEN',slot);
    if (isImage && (x<box[0]-1 || y<box[1]-1 || x+w>box[2]+1 || y+h>box[3]+1))
      error('ATTACHMENT_CROPPED',slot);
    const local = el.closest('[data-group]');
    slots.push({slot,group:group(el),b,asset:refs[0].slice(origin.length),
      nearby:local ? [...local.querySelectorAll('[data-fact]')].map(e=>e.dataset.fact) : [],
      image:isImage,position:style.backgroundPosition,size:style.backgroundSize,
      transform:style.transform, fit:style.objectFit, objectPosition:style.objectPosition,
      contentBox:isImage ? contentBox(el,style,b) : null,
      w:el.clientWidth-parseFloat(style.paddingLeft)-parseFloat(style.paddingRight),
      h:el.clientHeight-parseFloat(style.paddingTop)-parseFloat(style.paddingBottom)});
  }
  // Image.decode() detects broken CSS background images that img.complete cannot see.
  await Promise.all([...loaded].map(async src=>{
    const im=new Image(); im.src=src;
    try {await im.decode();} catch {error('BROKEN_IMAGE',src.slice(origin.length));}
  }));
  const svgs=Array.from(root.querySelectorAll('svg')).length;
  // A translation proof is optional. Only unpositioned, ordinary block siblings
  // qualify. Their facts, exact rects and style values are checked at comparison.
  const normal = s => (s.position==='static'||(s.position==='relative' &&
    [s.left,s.top,s.right,s.bottom].every(t=>t==='auto'||t==='0px'))) &&
    s.float==='none' && s.writingMode==='horizontal-tb' &&
    [s.transform,s.scale,s.rotate,s.translate].every(t=>t==='none');
  const flow=[];
  if(['block','flow-root'].includes(getComputedStyle(root).display) && root.childElementCount<=300){
    for (const el of root.children) {
      const cs=getComputedStyle(el), r=rect(el.getBoundingClientRect());
      const nodes=[el,...el.querySelectorAll('*')];
      const ids=nodes.filter(n=>n.hasAttribute('data-fact')).map(n=>n.dataset.fact);
      const safe=ids.length>0 && ['block','flow-root','flex','grid'].includes(cs.display) &&
        nodes.every(n=>normal(getComputedStyle(n)) && !n.matches('[data-slot],svg'));
      flow.push({rect:r,ids,safe,style:safe ? nodes.map(n=>{
        const s=getComputedStyle(n);
        return [s.font,s.letterSpacing,s.color,s.lineHeight,s.backgroundColor,s.textAlign,
                s.display,s.margin,s.padding,s.border,s.opacity,s.whiteSpace];
      }) : []});
    }
  }
  return {facts,slots,chars,lines,issues,svgs,unbound,flow};
}
