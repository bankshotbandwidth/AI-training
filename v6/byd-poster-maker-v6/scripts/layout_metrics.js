// Read-only, executed by the trusted host on the same frame as the hard checks.
// Report offsets rather than business strings. The caller can reconstruct lines using approved text.
() => {
  const root = document.querySelector('[data-canvas]');
  const base = root.getBoundingClientRect();
  const box = el => {
    const r = el.getBoundingClientRect();
    return [r.left-base.left,r.top-base.top,r.width,r.height].map(n=>Math.round(n*10)/10);
  };
  const groups = Array.from(root.querySelectorAll('[data-group]'), g => ({
    id:g.dataset.group, rect:box(g)
  }));
  const fields=[];
  const range=document.createRange();
  for(const el of root.querySelectorAll('[data-fact]')){
    const walk=document.createTreeWalker(el,NodeFilter.SHOW_TEXT);
    let t, offset=0, previous=null, approximate=false;
    const cuts=[], fonts=new Set(),weights=new Set();
    const lines=[];
    const source=el.textContent;
    const leading=Array.from(source.slice(0,source.length-source.trimStart().length)).length;
    while((t=walk.nextNode())){
      const style=getComputedStyle(t.parentElement);
      const vertical=style.writingMode.startsWith('vertical')||style.writingMode.startsWith('sideways');
      if(vertical || style.transform!=='none') approximate=true;
      let u=0;
      for(const ch of t.data){
        const idx=offset++-leading;
        const start=u; u+=ch.length;
        if(!ch.trim()) continue;
        range.setStart(t,start);range.setEnd(t,u);
        const r=range.getBoundingClientRect();
        if(!r.width || !r.height)continue;
        const fs=parseFloat(style.fontSize);
        fonts.add(Math.round(fs*100)/100);
        weights.add(style.fontWeight);
        const span=vertical?r.width:r.height,mid=vertical?(r.left+r.right)/2:(r.top+r.bottom)/2;
        // Cluster glyph row centers. This is a geometric approximation, not a pass/fail test.
        if(!previous || Math.abs(mid-previous.mid) > 0.52*Math.max(span,previous.span)){
          if(previous) cuts.push(idx);
          lines.push([r.left,r.top,r.right,r.bottom]);
        }
        const line=lines[lines.length-1];
        line[0]=Math.min(line[0],r.left);line[1]=Math.min(line[1],r.top);
        line[2]=Math.max(line[2],r.right);line[3]=Math.max(line[3],r.bottom);
        previous={mid,span};
      }
    }
    const rects=lines.map(([l,t,r,b])=>[l-base.left,t-base.top,r-l,b-t].map(Math.round));
    fields.push({id:el.dataset.fact,rect:box(el),fonts:[...fonts],weights:[...weights],
                 cuts,length:Array.from(source.trim()).length,line_rects:rects,approximate});
  }
  const media=Array.from(root.querySelectorAll('[data-slot]'),el=>{
    const st=getComputedStyle(el);
    const r=el.getBoundingClientRect();
    let a=base.left,b=base.top,c=base.right,d=base.bottom;
    for(let q=el.parentElement;q&&q!==root;q=q.parentElement){
      const s=getComputedStyle(q), z=q.getBoundingClientRect();
      if(s.overflowX!=='visible'){a=Math.max(a,z.left);c=Math.min(c,z.right);}
      if(s.overflowY!=='visible'){b=Math.max(b,z.top);d=Math.min(d,z.bottom);}
    }
    const overlap=Math.max(0,Math.min(c,r.right)-Math.max(a,r.left))*
                  Math.max(0,Math.min(d,r.bottom)-Math.max(b,r.top));
    return {id:el.dataset.slot,rect:box(el),box_visible_pct:r.width*r.height?
            Math.round(1000*overlap/(r.width*r.height))/10:0,
            fit:el.matches('img')?st.objectFit:st.backgroundSize,
            position:el.matches('img')?st.objectPosition:st.backgroundPosition};
  });
  return {fields,groups,media};
}
