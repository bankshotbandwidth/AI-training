#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Production Offline Headless Browser Renderer + 5D DOM & Chinese Typography Inspector.
- Auto-discovers local Edge / Chrome on corporate Windows/Mac PCs (zero 200MB download)
- Strictly blocks all external HTTP/HTTPS network requests (intranet parity guarantee)
- Checks: Broken Images, Vertical Canvas Overflow, Horizontal OOB, Text Collision,
          and Chinese Single-Character Orphan Wrap (Range.getClientRects)
- Supports --auto-long fallback to expand fixed canvas to long-poster mode on overflow
"""
import argparse
from contextlib import contextmanager, nullcontext
import hashlib
import shutil
import math
import uuid
import json
import os
import re
import sys
import time
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

if __package__:
    from .color_extractor import checked_raster
    from .canvas_facts import ASPECT_PRESETS, bind_assets, check_facts, read_facts, validate
else:
    from color_extractor import checked_raster
    from canvas_facts import ASPECT_PRESETS, bind_assets, check_facts, read_facts, validate

BROWSER_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/opt/chromium.org/chromium/chromium-browser",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
    "/usr/bin/google-chrome",
    "/usr/bin/google-chrome-stable",
    "/usr/bin/microsoft-edge",
]

DEFAULT_CHROME_ARGS = [
    "--no-sandbox",
    "--disable-dev-shm-usage",
    "--disable-gpu",
    "--font-render-hinting=none",
]

DOM_INSPECTOR_JS = """
() => {
  const issues = [], designWarnings = [];
  const canvas = document.querySelector('.poster-canvas') || document.body;
  const canvasRect = canvas.getBoundingClientRect();

  // 1. Broken images & aspect-ratio distortion check (catches squished/stretched photos missing object-fit)
  document.querySelectorAll('img').forEach((img, idx) => {
    if (!img.complete || img.naturalWidth === 0) {
      issues.push({
        type: 'BROKEN_IMAGE',
        severity: 'ERROR',
        target: img.getAttribute('src') || `img[${idx}]`,
        detail: 'Image failed to load or has zero naturalWidth'
      });
      return;
    }
    if (img.closest('[data-allow-stretch="true"]')) return;
    const st = window.getComputedStyle(img);
    if (st.display === 'none' || st.visibility === 'hidden' || parseFloat(st.opacity) === 0) return;
    const rect = img.getBoundingClientRect();
    const padX = parseFloat(st.paddingLeft || '0') + parseFloat(st.paddingRight || '0') +
                 parseFloat(st.borderLeftWidth || '0') + parseFloat(st.borderRightWidth || '0');
    const padY = parseFloat(st.paddingTop || '0') + parseFloat(st.paddingBottom || '0') +
                 parseFloat(st.borderTopWidth || '0') + parseFloat(st.borderBottomWidth || '0');
    const cw = rect.width - padX;
    const ch = rect.height - padY;
    if (cw <= 16 || ch <= 16 || img.naturalHeight <= 0) return;
    const fit = (st.objectFit || 'fill').toLowerCase();
    if (fit === '' || fit === 'fill') {
      const natRatio = img.naturalWidth / img.naturalHeight;
      const renRatio = cw / ch;
      const distortion = Math.max(renRatio / natRatio, natRatio / renRatio);
      if (distortion > 1.14) {
        issues.push({
          type: 'IMAGE_DISTORTED',
          severity: 'ERROR',
          target: img.getAttribute('alt') || (img.getAttribute('src') || `img[${idx}]`).slice(-40),
          text: `${img.naturalWidth}x${img.naturalHeight} -> ${Math.round(cw)}x${Math.round(ch)} (+${Math.round((distortion - 1) * 100)}%)`,
          detail: `Image aspect ratio distorted under object-fit: fill (natural ${img.naturalWidth}x${img.naturalHeight} vs rendered ${Math.round(cw)}x${Math.round(ch)}); add object-fit: cover (with object-position: center 20% for portraits) or object-fit: contain`
        });
      }
    }
  });

  // 2. Vertical canvas overflow on fixed-height canvas
  const csCanvas = window.getComputedStyle(canvas);
  const isFixed = canvas.classList.contains('fixed-9-16') || canvas.classList.contains('fixed-3-4') ||
                  (csCanvas.height !== 'auto' && !canvas.classList.contains('auto-long'));
  const overflowContent = [...canvas.querySelectorAll('img,svg,video')].some(el=>
    !el.closest('[data-decoration="true"],.bleed-watermark,.grain-overlay') &&
    el.getBoundingClientRect().bottom>canvasRect.bottom+4 && getComputedStyle(el).position!=='absolute');
  if (isFixed && overflowContent && canvas.scrollHeight > canvas.clientHeight + 4) {
    const overPx = canvas.scrollHeight - canvas.clientHeight;
    const hint = overPx <= 25 ? ` (仅超出 ${overPx}px，微调对应区块 padding/gap 即可修正)` : '';
    issues.push({
      type: 'CANVAS_VERTICAL_OVERFLOW',
      severity: 'ERROR',
      target: '.poster-canvas',
      overflowPx: overPx,
      repair: overPx > 25
        ? `至少腾出 ${overPx}px。优先将纵排区并排，合计缩减图框高度与区间距。保留图文、码和指定画幅，勿隐藏溢出。`
        : `收紧区块间距至少 ${overPx}px。`,
      detail: `scrollHeight (${canvas.scrollHeight}px) exceeds clientHeight (${canvas.clientHeight}px) by ${overPx}px${hint}`
    });
  }

  // 3. Horizontal OOB, internal clipping, and collect text leaves
  const textLeaves = [];
  document.querySelectorAll('h1, h2, h3, h4, p, li, span, div').forEach((el) => {
    if (el.classList.contains('bleed-watermark') || el.classList.contains('grain-overlay')) return;
    const style = window.getComputedStyle(el);
    if (style.display === 'none' || style.visibility === 'hidden' || parseFloat(style.opacity) === 0) return;

    const rect = el.getBoundingClientRect();
    if (rect.width === 0 || rect.height === 0) return;

    if ((style.overflowY === 'hidden' || style.overflow === 'hidden') && el.scrollHeight > el.clientHeight + 6) {
      issues.push({
        type: 'TEXT_CLIPPED_VERTICAL',
        severity: 'WARN',
        target: el.tagName + (el.className ? '.' + String(el.className).trim().split(/\\s+/)[0] : ''),
        text: (el.innerText || '').slice(0, 28),
        detail: `scrollHeight(${el.scrollHeight}) > clientHeight(${el.clientHeight})` +
          (el.parentElement && getComputedStyle(el.parentElement).flexDirection.startsWith('column') &&
           getComputedStyle(el.parentElement).display.includes('flex') && Number(style.flexShrink)>0
           ? '。纵向 flex 可能压扁此栏，设 flex-shrink:0，给文字留足行高并减小邻近图片和间距。' : '')
      });
    }

    if (el.children.length === 0 && (el.innerText || '').trim().length > 0) {
      textLeaves.push({ el, rect, text: el.innerText.trim().slice(0, 24) });
      if (!el.closest('[data-decoration="true"]') && (rect.right > canvasRect.right + 4 || rect.left < canvasRect.left - 4)) {
        issues.push({
          type: 'OUT_OF_BOUNDS_HORIZONTAL',
          severity: 'ERROR',
          target: el.tagName,
          text: el.innerText.trim().slice(0, 24),
          detail: `Box [${Math.round(rect.left)}, ${Math.round(rect.right)}] outside canvas [0, ${Math.round(canvasRect.width)}]`
        });
      }
    }
  });

  // Measure once per visible text run. CSS pixels are independent of export scale.
  const lines=[], seenStyles=new Map(), clips=new Map(), readability=[], colors=[];
  const css=n=>{if (!seenStyles.has(n)) seenStyles.set(n,getComputedStyle(n));return seenStyles.get(n)};
  const path=n=>n.id?'#'+n.id:n.localName+'.'+[...n.classList].slice(0,2).join('.')+'['+
    (n.parentElement ? [...n.parentElement.children].indexOf(n)+1:1)+']';
  function clip(n) {
    if (clips.has(n)) return clips.get(n);
    const s=css(n), parent=n===canvas ? {x:canvasRect.left,y:canvasRect.top,r:canvasRect.right,b:canvasRect.bottom,opacity:1} : clip(n.parentElement);
    const box={...parent, opacity:parent.opacity * Number(s.opacity)};
    if(s.display==='none'||s.contentVisibility==='hidden'||s.filter.includes('opacity(0)')) box.opacity=0;
    if (s.overflowX!=='visible'||s.overflowY!=='visible') {
      const r=n.getBoundingClientRect();
      if (s.overflowX!=='visible'){box.x=Math.max(box.x,r.left);box.r=Math.min(box.r,r.right);}
      if (s.overflowY!=='visible'){box.y=Math.max(box.y,r.top);box.b=Math.min(box.b,r.bottom);}
    }
    clips.set(n,box);return box;
  }
  function foreground(el) {
    const s=css(el);
    return (el.ownerSVGElement?s.fill:s.webkitTextFillColor||s.color);
  }
  function rgba(c){return (c.match(/[0-9.]+/g)||[]).map(Number)}
  function mix(f,b,a=f[3]??1){return b.slice(0,3).map((v,i)=>f[i]*a+v*(1-a))}
  function lum(c){return c.slice(0,3).reduce((a,k,i)=>a+[.2126,.7152,.0722][i]*(k<=10.31475?k/3294.6:((k/255+.055)/1.055)**2.4),0)}
  function contrast(el,rect,px) {
    const fg=rgba(foreground(el)); if(fg.length<3)return;
    const stack=[];let texture=false, reachedCanvas=false;
    for(let n=el;n;n=n.parentElement){
      const s=css(n), bg=rgba(s.backgroundColor);
      if (s.backgroundImage!=='none'||+s.opacity<1) texture=true;
      stack.push(bg); reachedCanvas=n===canvas;
      if(bg.length===3||n===canvas)break;
    }
    if(reachedCanvas){
      const under=document.elementsFromPoint(rect.x+rect.width/2,rect.y+rect.height/2);
      if(under.some(n=>!n.contains(el)&&(n.tagName==="IMG"||css(n).backgroundImage!=="none")))texture=true;
    }
    let bg=[255,255,255];
    for(const layer of stack.reverse()) if(layer.length>=3)bg=mix(layer,bg);
    const a=lum(mix(fg,bg)),b=lum(bg),ratio=(Math.max(a,b)+.05)/(Math.min(a,b)+.05);
    const threshold=px>=24||(px>=18.66 && +css(el).fontWeight>=700)?3:4.5;
    const record={target:path(el),ratio:+ratio.toFixed(2),threshold};
    if(texture || el.closest('svg') || !stack.some(c=>c.length===3)) {
      record.sample=[rect.left-canvasRect.left,rect.top-canvasRect.top,rect.width,rect.height,...fg.slice(0,3)];
    }
    colors.push(record);
  }
  const metrics=document.createElement("canvas").getContext("2d");
  const walker=document.createTreeWalker(canvas,NodeFilter.SHOW_TEXT);
  let node;
  while ((node=walker.nextNode())) {
    const el=node.parentElement, text=node.nodeValue.trim();
    if(!text||el.closest('script,style,metadata,title,desc,defs,noscript,template,.bleed-watermark,.grain-overlay,[data-decoration="true"]'))continue;
    const s=css(el), c=clip(el), fill=foreground(el);
    if(c.opacity<.05||s.visibility!=='visible'||fill==='none'||rgba(fill)[3]===0)continue;
    const range=document.createRange(); range.selectNodeContents(node);
    let rects=[...range.getClientRects()];
    let factor=1;
    if (el.ownerSVGElement && el.getScreenCTM) {
      const m=el.getScreenCTM(); if(!m)continue;
      factor=Math.hypot(m.c,m.d);
      if(el.childNodes.length===1&&el.getBBox){
        const b=el.getBBox(), pts=[b.x,b.x+b.width].flatMap(x=>[b.y,b.y+b.height].map(y=>new DOMPoint(x,y).matrixTransform(m)));
        const xs=pts.map(p=>p.x),ys=pts.map(p=>p.y);
        rects=[DOMRect.fromRect({x:Math.min(...xs),y:Math.min(...ys),width:Math.max(...xs)-Math.min(...xs),height:Math.max(...ys)-Math.min(...ys)})];
      }
    } else {
      for(let n=el;n;n=n.parentElement){
        if(css(n).transform!=='none'){const m=new DOMMatrix(css(n).transform);factor*=Math.hypot(m.c,m.d)}
        if(n===canvas)break;
      }
    }
    const px=parseFloat(s.fontSize)*factor, target=path(el);
    if (!rects.some(r=>r.width>0&&r.height>0))continue;
    const role=el.closest('h1,.h1,.hero-title,.main-title')?'title':el.closest('.sp-name,[data-slot="name"],[data-role="name"]')?'name':
      el.closest('p,time,li,[data-agenda-field],.tl-time,[data-role="date"],[data-role="venue"],[data-role="body"]')?'body':'label';
    const floor={title:76,name:44,body:32,label:24}[role];
    if(canvasRect.width===1080&&canvasRect.height>=1080) {
      const mobile=+(px*360/canvasRect.width).toFixed(2);
      if(px<floor || (role==='body' && mobile<12)) readability.push({target,role,px:+px.toFixed(2),mobile,floor});
    }
    if (!el.ownerSVGElement && s.writingMode==="horizontal-tb" && rects.length>1 &&
        !el.closest("h1,h2,h3,.main-title,.hero-title,.tl-topic,.tl-name") &&
        /[\\u4e00-\\u9fff]$/.test(text) && rects.at(-1).width<=px*1.35 && rects.at(-1).top>rects[0].top+px*.6) {
      designWarnings.push({type:"BODY_ORPHAN_WRAP",severity:"WARN",target,
        detail:"Keep the final word together. Widen the column or use text-wrap:balance."});
    }
    contrast(el,rects[0],px);
    for(const r of rects) {
      if(r.width<1||r.height<1)continue;
      const left=Math.max(r.left,c.x),right=Math.min(r.right,c.r),top=Math.max(r.top,c.y),bottom=Math.min(r.bottom,c.b);
      const cut=Math.max(left-r.left,r.right-right,top-r.top,r.bottom-bottom);
      if(cut>Math.max(3,px*.14)){
        const outside=r.bottom>canvasRect.bottom+3||r.top<canvasRect.top-3;
        issues.push({type:outside?'CANVAS_VERTICAL_OVERFLOW':'TEXT_CLIPPED',target,severity:'ERROR',
          clippedPx:Math.round(cut),detail:'Reduce spacing or widen the text container; keep required copy.'});
      }
      // Range includes the font's leading. For a large display numeral beside a
      // smaller caption, keep ink bounds too, to disambiguate adjacent rows.
      let inkTop=top, inkBottom=bottom;
      if(!el.ownerSVGElement && rects.length===1 && s.writingMode==="horizontal-tb"){
        metrics.font=s.fontWeight+" "+s.fontSize+" "+s.fontFamily;
        const m=metrics.measureText(text);
        const baseline=r.top+m.fontBoundingBoxAscent*factor;
        inkTop=Math.max(top,baseline-m.actualBoundingBoxAscent*factor);
        inkBottom=Math.min(bottom,baseline+m.actualBoundingBoxDescent*factor);
      }
      if(right-left>1&&bottom-top>1)lines.push({el,node,left,right,top,bottom,target,px,inkTop,inkBottom});
    }
  }
  lines.sort((a,b)=>a.top-b.top);
  // Use visible text runs, including headings with multiple sizes and weights.
  const headingSelector='h1,.h1,.hero-title,.main-title,[data-slot="title"]';
  const titleLines=lines.filter(r=>!r.el.ownerSVGElement &&
    (r.el.closest(headingSelector) || (r.px>=76 && r.el.closest('.title'))));
  const titleGroups=new Map();
  for(const run of titleLines){
    const h=run.el.closest(headingSelector) || run.el.closest('.title');
    if(!titleGroups.has(h))titleGroups.set(h,[]);
    const rows=titleGroups.get(h);
    const last=rows.at(-1);
    if(last && run.top<last.bottom-run.px*.3)last.width+=run.right-run.left;
    else rows.push({width:run.right-run.left,top:run.top,bottom:run.bottom,px:run.px});
  }
  const heading=[...titleGroups.keys()][0];
  const exportTitle=(heading || [...lines].sort((a,b)=>b.px-a.px)[0]?.el)?.innerText || '';
  for(const [h,rows] of titleGroups){
    if(canvas.hasAttribute('data-layout') && (rows.length>3 || rows.some(row=>row.px<75.9)))
      issues.push({type:'TITLE_CAPACITY',severity:'ERROR',target:path(h),detail:'标题超出本结构的三行容量，保留原文换版。'});
    const end=rows.at(-1);
    if(rows.length>1 && end.width<end.px*1.32 && rows[0].width>2.2*rows[0].px &&
       css(h).writingMode==='horizontal-tb' && /[一-龥]$/.test(h.innerText.trim()))
      designWarnings.push({type:'TITLE_ORPHAN',severity:'WARN',target:path(h),detail:'按词断行，短标题尽量整行，避免单字收尾。'});
  }
  const titlePx=Math.max(0,...titleLines.map(r=>r.px));
  const remaining=lines.filter(r=>!r.el.ownerSVGElement && !titleLines.includes(r));
  const bodySizes=remaining.map(r=>r.px).sort((a,b)=>a-b);
  const bodyMedian=bodySizes[Math.floor(bodySizes.length/2)] || 0;
  const ratio=bodyMedian && titlePx ? +(titlePx/bodyMedian).toFixed(2) : null;
  const composition={
    titleRows:[...titleGroups.values()].reduce((n,rows)=>n+rows.length,0),
    titlePx:Math.round(titlePx),bodyMedian:Math.round(bodyMedian),ratio,
    titleTop:titleLines.length ? +((titleLines[0].top-canvasRect.top)/canvasRect.height).toFixed(3) : null,
    titleLeft:titleLines.length ? +((Math.min(...titleLines.map(r=>r.left))-canvasRect.left)/canvasRect.width).toFixed(3) : null,
    titleFamily:titleLines.length ? css(titleLines[0].el).fontFamily.split(',')[0].replace(/["']/g,'') : null,
    titleWeight:titleLines.length ? css(titleLines[0].el).fontWeight : null
  };
  if(ratio && ratio<1.65 && remaining.length>=4)
    designWarnings.push({type:'FLAT_TYPE_SCALE',severity:'WARN',target:'.poster-canvas',
      ratio,detail:'标题与辅助信息字号接近。若缺少主次，增大标题或加强字重，不缩正文。'});
  // Check actual paint order for heading lines, including <br> and block spans.
  // Only block proven opaque covers. Cutouts and containment margins can be clear.
  const opaqueImages = new Map();
  function solidPhoto(img){
    if(opaqueImages.has(img))return opaqueImages.get(img);
    let solid=false;
    try {
      const ctx=document.createElement('canvas').getContext('2d');
      ctx.canvas.width=ctx.canvas.height=48;
      ctx.drawImage(img,0,0,48,48);
      solid=ctx.getImageData(0,0,48,48).data.every((v,i)=>i%4!==3 || v===255);
    } catch (_) { /* local cross-origin images cannot be sampled */ }
    opaqueImages.set(img,solid);
    return solid;
  }
  for(const line of titleLines){
    const y=(line.inkTop+line.inkBottom)/2;
    const blocked=new Map();
    for(let i=0;i<12;i++){
      const x=line.left+(line.right-line.left)*(i+.5)/12;
      const stack=document.elementsFromPoint(x,y), end=stack.indexOf(line.el);
      if(end<1)continue;
      const img=stack.slice(0,end).find(n=>n.tagName==='IMG' && !line.el.contains(n) &&
          css(n).objectFit==='cover' && clip(n).opacity>=.98 && css(n).filter==='none');
      if(img && solidPhoto(img))blocked.set(img,1+(blocked.get(img)||0));
    }
    for(const [photo,hits] of blocked) if(hits>=3) {
      issues.push({type:'TITLE_BEHIND_PHOTO',severity:'ERROR',target:line.target,other:path(photo),
        detail:'前景照片盖住标题。给标题与人像独立区域，移除越界绝对定位，保留完整可见的标题与人脸。'});
    }
  }
  const shortMarks=new Set();
  for(const {el,text} of textLeaves){
    if(el.closest('[data-allow-dup="true"],svg'))continue;
    const mark=text.replace(/[·• 　]/g,'');
    if(mark.length<5 || mark.length>16 || !/[一-龥]/.test(mark))continue;
    if(shortMarks.has(mark)){
      designWarnings.push({type:'REPEATED_SHORT_COPY',severity:'WARN',target:path(el),
        detail:'核对眉题、主标题与副标。删除同义重复，合法重复标 data-allow-dup。'});
      break;
    }
    shortMarks.add(mark);
  }
  let active=[],edge=canvasRect.top;
  const gaps=[];
  for(const r of lines){
    active=active.filter(a=>a.bottom>r.top);
    for(const a of active){
      if(a.node===r.node)continue;
      const dx=Math.min(a.right,r.right)-Math.max(a.left,r.left),dy=Math.min(a.bottom,r.bottom)-r.top;
      if(dx<3||dy<Math.min(a.bottom-a.top,r.bottom-r.top)*.55)continue;
      if(Math.min(a.inkBottom,r.inkBottom)-Math.max(a.inkTop,r.inkTop)<2)continue;
      if(dx<Math.min(6,Math.min(r.right-r.left,a.right-a.left)*.35))continue;
      issues.push({type:'TEXT_COLLISION',severity:'ERROR',target:a.target,other:r.target,
        overlapX:Math.round(dx),overlapY:Math.round(dy),detail:'Separate these text runs. Widen the column or wrap labels.'});
    }
    active.push(r);
    if(edge>canvasRect.top && r.top>edge+16)gaps.push([edge,r.top]);
    edge=Math.max(edge,r.bottom);
  }
  // Measure painted photo areas. Do not count letterboxing as occupied.
  composition.frames=[];
  const subjects=[];
  for(const n of canvas.querySelectorAll('img,svg')){
    if(n.closest('[data-decoration="true"]')||css(n).visibility!=='visible'||clip(n).opacity<.05)continue;
    let r=n.getBoundingClientRect();
    if(r.width<=60||r.height<=60||r.left>=canvasRect.right||r.right<=canvasRect.left||
       r.top>=canvasRect.bottom||r.bottom<=canvasRect.top)continue;
    if(n.naturalWidth && n.naturalHeight){
      const fit=css(n).objectFit, ratio=(r.width/r.height)/(n.naturalWidth/n.naturalHeight);
      const fraction=Math.min(ratio,1/ratio);
      const pos=css(n).objectPosition.split(' ').map(v=>v.endsWith('%')?parseFloat(v)/100:.5);
      const entry={fit,keep:fit==='cover'?+fraction.toFixed(3):1,fill:fit==='contain'?+fraction.toFixed(3):1,
                   x:Math.round(r.left-canvasRect.left),y:Math.round(r.top-canvasRect.top),
                   width:Math.round(r.width),height:Math.round(r.height)};
      composition.frames.push(entry);
      if(fit==='contain'){
        const width=r.width*Math.min(1,1/ratio),height=r.height*Math.min(1,ratio);
        r=DOMRect.fromRect({x:r.left+pos[0]*(r.width-width),y:r.top+pos[1]*(r.height-height),width,height});
        if(fraction<.68 && Math.min(width,height)>160)
          designWarnings.push({type:'LOW_FRAME_FILL',severity:'WARN',target:path(n),fill:entry.fill,
            detail:'原图完整但空边较宽。可放大实物，图框贴近原图比例，保持 contain。'});
      } else if(fit==='cover' && fraction<.5 && (r.width>=canvasRect.width*.80 || r.height>=canvasRect.height*.75))
        designWarnings.push({type:'HERO_CROP',severity:'WARN',target:path(n),keep:entry.keep,
          detail:'宽景裁去过半。核实主体，必要时调位置或图框，纹理可保留。'});
    }
    subjects.push(r);
  }
  const cells=new Uint8Array(192);
  const col=x=>Math.max(0,Math.min(12,(x-canvasRect.left)*12/canvasRect.width));
  const row=y=>Math.max(0,Math.min(16,(y-canvasRect.top)*16/canvasRect.height));
  for(const r of [...lines,...subjects.filter(r=>r.width*r.height<canvasRect.width*canvasRect.height*.8)]){
    for(let y=Math.floor(row(r.top));y<row(r.bottom);y++)
      for(let x=Math.floor(col(r.left));x<col(r.right);x++)cells[12*y+x]=1;
  }
  const half=offset=>cells.reduce((n,v,i)=>n+(i%12>=offset&&i%12<offset+6?v:0),0);
  composition.sideCells=[half(0),half(6)];
  composition.bottomPx=Math.round(canvasRect.height*(1-(Math.floor(cells.lastIndexOf(1)/12)+1)/16));
  if(lines.length>=7 && canvasRect.height>canvasRect.width && !canvas.hasAttribute('data-whitespace')
     && !subjects.some(r=>r.width*r.height>canvasRect.width*canvasRect.height*.8)){
    for(const offset of [0,6]){
      let rows=0;
      while(rows<16 && !cells.slice(12*rows+offset,12*rows+offset+6).some(Boolean))rows++;
      if(rows>=7 && half(6-offset)>55)
        designWarnings.push({type:'SIDE_VOID',severity:'WARN',target:'.poster-canvas',side:offset?'right':'left',
          detail:'一侧上部大面积空白，若非有意留白，尝试移动照片或标题。'});
    }
  }
  const empty=gaps.filter(([a,b])=>!subjects.some(r=>Math.min(b,r.bottom)-Math.max(a,r.top)>(b-a)*.4)).map(([a,b])=>Math.round(b-a));
  const largestGap=Math.max(0,...empty);
  if(canvasRect.height>canvasRect.width && largestGap>canvasRect.height*.22)
    designWarnings.push({type:'INTERNAL_WHITESPACE',severity:'WARN',gapPx:largestGap,target:'.poster-canvas',detail:'Group related content or enlarge the main subject.'});
  // Estimate empty bands between actual subjects. Keep background art and intentional space non-blocking.
  const bands=[...lines,...subjects.filter(r=>r.height<canvasRect.height*.85)].sort((a,b)=>a.top-b.top);
  let lastBottom=canvasRect.top, voidBand=null;
  for(const r of bands){
    if(lastBottom>canvasRect.top && r.top>lastBottom && (!voidBand||r.top-lastBottom>voidBand.height))
      voidBand={start:Math.round(lastBottom-canvasRect.top),height:Math.round(r.top-lastBottom)};
    lastBottom=Math.max(lastBottom,r.bottom);
  }
  composition.voidBand=voidBand;
  if(canvasRect.height>canvasRect.width && voidBand && voidBand.height>canvasRect.height*.145 &&
     voidBand.start+voidBand.height>canvasRect.height*.71 && lines.length>=7)
    designWarnings.push({type:'ISOLATED_FOOTER',severity:'WARN',target:'.poster-canvas',...voidBand,
      detail:'末栏上方若无主体，约可回收'+Math.max(0,Math.round(voidBand.height-.1*canvasRect.height))+'px，分给主图和组距，勿移至底部。' });
  // A large gap is a geometry signal, not a reason to reject sparse art.
  // Identify the containing layout, without changing HTML or making a new render.
  if (voidBand && canvasRect.height>canvasRect.width && voidBand.height>canvasRect.height*.18 &&
      subjects.length && lines.length>=6) {
    const y=canvasRect.top+voidBand.start+voidBand.height/2;
    const boxes=[canvas,...canvas.querySelectorAll('section,div,main,article,footer')].map(el=>{
      const s=css(el),r=el.getBoundingClientRect();
      if(!['grid','flex'].includes(s.display)||r.width<canvasRect.width*.6||r.top>=y||r.bottom<=y)return null;
      const inner=[...el.children].map(c=>c.getBoundingClientRect()).filter(t=>t.width&&t.height);
      if(!inner.some(a=>a.bottom<=y)||!inner.some(a=>a.top>=y))return null;
      return {height:r.height,box:el===canvas?'.poster-canvas':el.tagName.toLowerCase(),
              display:s.display,alignment:s.justifyContent};
    }).filter(Boolean).sort((a,b)=>a.height-b.height);
    const box=boxes[0];
    const recover=Math.round(voidBand.height-.1*canvasRect.height);
    composition.balanceHint='内部空段约'+voidBand.height+'px，可回收约'+recover+'px。'+
      (box&&box.display==='grid'?'检查网格是否有空的1fr行，合并空行并让图片承接余量。':
       '检查自动外边距和两端分散，控制组距并放大主体。')+
      '让上下外边距共同吸收余量，保留有意留白。';
  }
  // Check rendered CSS instead of trusting a matching data-tone attribute.
  const paint={tone:canvas.dataset.tone || null,used:[],outside:[],verified:false};
  const locked=css(canvas).getPropertyValue('--palette-lock').trim()==='1';
  if(locked || (paint.tone && /^t[0-9]+$/.test(paint.tone))){
    const selector=locked?':root':'.poster-canvas[data-tone="'+paint.tone+'"]';
    const palette=new Set(), observed=new Set(), conflicts=new Set();
    const hex=c=>'#'+c.slice(0,3).map(v=>Math.round(v).toString(16).padStart(2,'0')).join('').toUpperCase();
    const expected={};
    for(const sheet of document.styleSheets){
      let rules;
      try { rules=sheet.cssRules; } catch (_) { continue; }
      for(const rule of rules){
        if(rule.selectorText!==selector)continue;
        for(const key of rule.style){
          const value=rule.style.getPropertyValue(key).trim().toUpperCase();
          if(key.startsWith('--')&&/^#[0-9A-F]{6}$/.test(value)&&!(key in expected)){
            expected[key]=value;palette.add(value);
          }
        }
      }
    }
    if(expected['--accent'] && expected['--ink'] && expected['--bg']){
      paint.verified=true;
      for(const k of ['--accent','--ink','--bg']){
        if(css(canvas).getPropertyValue(k).trim().toUpperCase()!==expected[k])conflicts.add(k);
      }
      const check=(value)=>{
        if(!/^rgba?\\(/.test(value))return;
        const rgb=rgba(value);
        if(rgb.length<3||(rgb[3]??1)<.65)return;
        const code=hex(rgb);
        observed.add(code);
        // Preserve neutrals and translucent overlays. A distinct saturated accent must be intentional.
        if(!palette.has(code)&&Math.max(...rgb.slice(0,3))-Math.min(...rgb.slice(0,3))>=44)
          conflicts.add(code);
      };
      for(const el of new Set(lines.map(r=>r.el)))if(!el.closest('svg'))check(foreground(el));
      for(const el of [canvas,...canvas.querySelectorAll('*')]){
        if(el.closest('svg,script,style,template')||!el.getClientRects().length)continue;
        const s=css(el), r=el.getBoundingClientRect();
        if(s.visibility!=='visible'||clip(el).opacity<.65||r.right<=canvasRect.left||
           r.left>=canvasRect.right||r.top>=canvasRect.bottom||r.bottom<=canvasRect.top)continue;
        check(s.backgroundColor);
        for(const edge of ['Top','Right','Bottom','Left'])
          if(parseFloat(s['border'+edge+'Width']))check(s['border'+edge+'Color']);
      }
      paint.used=[...observed].slice(0,32);
      paint.outside=[...conflicts].slice(0,8);
      if(conflicts.size)issues.push({type:'TONE_OVERRIDE',target:'.poster-canvas',severity:'ERROR',
        outside:paint.outside,detail:'取色模式下强调色超出实测色板。删去变量覆盖，文字用 var(--ink)，强调用 var(--accent) 或 var(--detail)。用户指定色或自由配色请移除 data-tone。'});
    }
  }
  const repeatedGap=empty.find(g=>g>120 && empty.filter(v=>Math.abs(v-g)<=6).length>=3);
  if(repeatedGap)designWarnings.push({type:'REPEATED_SPACING',severity:'WARN',gapPx:repeatedGap,target:'.poster-canvas',detail:'Use smaller spacing within information groups.'});

  // 5. Chinese single-character orphan wrap check on headlines & card titles
  const headlineSelector = 'h1, h2, h3, .main-title, .hero-title, .h1-main, .h1-big, .sec-h1, .sec-main-h1, .tl-topic, .tl-name';
  document.querySelectorAll(headlineSelector).forEach((el) => {
    if (el.classList.contains('bleed-watermark')) return;
    const style = window.getComputedStyle(el);
    if (style.display === 'none' || style.visibility === 'hidden') return;

    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, null);
    let node;
    while ((node = walker.nextNode())) {
      const raw = node.nodeValue || '';
      const trimmed = raw.trim();
      if (trimmed.length < 4) continue;
      // A rotated single fragment has different per-glyph y coordinates but is one line.
      const fragment = document.createRange();
      fragment.selectNodeContents(node);
      if (fragment.getClientRects().length === 1) continue;
      // In vertical text a line is a column, so group by horizontal center.
      const vertical = style.writingMode.startsWith("vertical");
      const lines = [];
      for (let i = 0; i < raw.length; i++) {
        if (/\\s/.test(raw[i])) continue;
        const range = document.createRange();
        range.setStart(node, i);
        range.setEnd(node, i + 1);
        const rects = range.getClientRects();
        if (!rects.length) continue;
        const axis = vertical ? rects[0].left + rects[0].width/2 : rects[0].top;
        const top = Math.round(axis / 6) * 6;
        let lineObj = lines.find(l => Math.abs(l.top - top) <= 8);
        if (!lineObj) {
          lineObj = { top, chars: '' };
          lines.push(lineObj);
        }
        lineObj.chars += raw[i];
      }
      if (lines.length >= 2) {
        const lastLine = lines[lines.length - 1].chars.replace(/[。，、！？：；,.!?;:）】」》]/g, '');
        if (lastLine.length === 1) {
          issues.push({
            type: 'CHINESE_ORPHAN_WRAP',
            severity: 'WARN',
            target: el.tagName + (el.className ? '.' + String(el.className).trim().split(/\\s+/)[0] : ''),
            text: trimmed.slice(0, 26),
            detail: `Headline wrapped with single orphan char "${lines[lines.length - 1].chars}" on last line`
          });
        }
      }
    }
  });

  // 6. Duplicate header text check (brand_mark vs org_name vs kicker)
  const headerSlots = [];
  document.querySelectorAll('[data-slot="brand_mark"], [data-slot="org_name"], [data-slot="kicker"]').forEach((el) => {
    const style = window.getComputedStyle(el);
    if (style.display === 'none' || style.visibility === 'hidden' || parseFloat(style.opacity) === 0) return;
    const raw = (el.innerText || '').trim();
    const norm = raw.replace(/[\\s·•/\\\\|×xX\\-—_]+/g, '').toLowerCase();
    if (norm.length >= 2) {
      headerSlots.push({ slot: el.getAttribute('data-slot'), raw, norm });
    }
  });
  for (let i = 0; i < headerSlots.length; i++) {
    for (let j = i + 1; j < headerSlots.length; j++) {
      const a = headerSlots[i], b = headerSlots[j];
      if (a.slot === b.slot) continue;
      const shorter = a.norm.length <= b.norm.length ? a : b;
      const longer = a.norm.length <= b.norm.length ? b : a;
      if (a.norm === b.norm || (shorter.norm.length >= 4 && longer.norm.includes(shorter.norm))) {
        issues.push({
          type: 'DUPLICATE_HEADER_TEXT',
          severity: 'ERROR',
          target: `${a.slot} vs ${b.slot}`,
          text: `${a.raw.slice(0, 24)} / ${b.raw.slice(0, 24)}`,
          detail: `Header slot "${a.slot}" ("${a.raw}") duplicates "${b.slot}" ("${b.raw}"); keep kicker as English/short label and avoid repeating org_name/brand_mark`
        });
      }
    }
  }

  // 7. Missing declared asset check (prevents silent image evaporation)
  document.querySelectorAll('[data-missing-asset]').forEach((el) => {
    const missingPath = el.getAttribute('data-missing-asset') || '';
    const slot = el.getAttribute('data-slot') || 'asset';
    issues.push({
      type: 'MISSING_ASSET',
      severity: 'ERROR',
      target: slot,
      text: missingPath.slice(-48),
      detail: `Declared asset path does not exist on disk: "${missingPath}"`
    });
  });

  // 8. Cross-block duplicate content check (catches repeated info items across cards/sections; supports data-allow-dup="true")
  const seenBlocks = new Map();
  const contentCandidates = Array.from(canvas.querySelectorAll('h1, h2, h3, h4, p, li, div, span')).filter((el) => {
    if (el.hasAttribute('data-slot') || el.querySelector('[data-agenda-field]')) return false;
    if (el.closest('[data-allow-dup="true"]')) return false;
    if (el.querySelector('h1, h2, h3, h4, p, li, div, section, article')) return false;
    const style = window.getComputedStyle(el);
    if (style.display === 'none' || style.visibility === 'hidden' || parseFloat(style.opacity) === 0) return false;
    const r = el.getBoundingClientRect();
    return r.width > 10 && r.height > 10;
  });
  contentCandidates.forEach((el) => {
    const raw = (el.innerText || '').trim();
    const norm = raw.replace(/[\\s·•/\\\\|×xX\\-—_:：,，。！!？?]+/g, '').toLowerCase();
    if (norm.length < 10) return;
    if (seenBlocks.has(norm)) {
      const prev = seenBlocks.get(norm);
      if (prev.count === 1) {
        issues.push({
          type: 'DUPLICATE_CONTENT_TEXT',
          severity: 'WARN',
          target: el.tagName + (el.className ? '.' + String(el.className).trim().split(/\\s+/)[0] : ''),
          text: raw.slice(0, 32),
          detail: `Duplicate content text detected across blocks: "${raw.slice(0, 40)}"`
        });
      }
      prev.count += 1;
    } else {
      seenBlocks.set(norm, { raw, count: 1 });
    }
  });

  // Foreground photos can collide without clipping text. Intentional collages
  // and transparent cutouts are possible, so report this as a design warning.
  const photos = [...canvas.querySelectorAll('img')].map(el=>({el,rect:el.getBoundingClientRect()}))
    .filter(({el,rect:r})=>el.complete && el.naturalWidth && Math.min(r.width,r.height)>48 &&
      r.width<canvasRect.width*.80 && r.height<canvasRect.height*.75 &&
      css(el).visibility==='visible' && clip(el).opacity>=.9);
  for(let i=0;i<photos.length;i++){
    const {el:a,rect:r}=photos[i];
    if(css(a).objectFit==='cover' && !a.closest('[data-decoration="true"]')){
      const ratio=(r.width/r.height)/(a.naturalWidth/a.naturalHeight);
      const retained=Math.min(ratio,1/ratio);
      if(retained<.5) designWarnings.push({type:'PHOTO_CROP',severity:'WARN',target:path(a),
        retainedPct:Math.round(100*retained),detail:'前景照可见面积低于一半，核实主体完整，改用原图比例或 contain。'});
    }
    for(const {el:b,rect:t} of photos.slice(i+1)){
      const w=Math.min(r.right,t.right)-Math.max(r.left,t.left);
      const h=Math.min(r.bottom,t.bottom)-Math.max(r.top,t.top);
      if(w<=0 || h<=0) continue;
      const fraction=w*h/Math.min(r.width*r.height,t.width*t.height);
      if(fraction>=.20) designWarnings.push({type:'PHOTO_OVERLAP',severity:'WARN',
        target:path(a)+' / '+path(b), overlapPct:Math.round(100*fraction),
        detail:'核对人像与实物图是否互相遮挡，分行或使用独立网格列。'});
    }
  }

  // A deliberately subtle texture is fine. Ask for a visual check only if a
  // sampled image is the sole large graphic and has very little opacity.
  if(canvas.dataset.tone && !photos.some(({rect:r})=>r.width*r.height>canvasRect.width*canvasRect.height*.055)){
    for(const img of canvas.querySelectorAll('img')){
      const r=img.getBoundingClientRect(), opacity=clip(img).opacity;
      if(r.width>=canvasRect.width*.8 && r.height>=canvasRect.height*.3 && opacity>0 && opacity<.45 &&
         !img.closest('[data-decoration="true"]')){
        designWarnings.push({type:'FAINT_HERO',severity:'WARN',target:path(img),
          opacity:+opacity.toFixed(2),detail:'核对色源图是否可辨。保留清晰局部，遮罩仅覆盖文字侧。'});
        break;
      }
    }
  }
  const scans=textLeaves.filter(({el,text})=>!el.closest('[data-allow-dup="true"]') &&
    text.includes('扫码') && clip(el).opacity>.5);
  if(scans.some(({rect:r},i)=>scans.slice(i+1).some(({rect:t})=>
      Math.abs(t.top-r.top)<canvasRect.height*.09 && Math.abs(t.left-r.left)<canvasRect.width*.22))){
    designWarnings.push({type:'REPEATED_SCAN_COPY',severity:'WARN',target:'.poster-canvas',
      detail:'相邻扫码提示可能重复，同一入口仅保留一处用途。'});
  }

  // Compare actual chart headings with visible HTML. Never count SVG metadata or legend labels.
  const normalizedTitle = s => s.replace(/\\s+/g,'');
  for (const svg of canvas.querySelectorAll('svg[aria-label]')) {
    if (!svg.querySelector('[data-item-id]') || svg.closest('[data-allow-dup="true"]')) continue;
    const labels = new Set([...svg.querySelectorAll('[data-item-id] text')]
      .filter(t=>t.getBoundingClientRect().width>0 && css(t).visibility==='visible' && clip(t).opacity>0)
      .map(t=>normalizedTitle(t.textContent)).filter(t=>t.length>=2 && /[a-zA-Z\\u4e00-\\u9fff]/.test(t)));
    const repeated = new Set(contentCandidates.filter(el=>!el.querySelector('svg') && clip(el).opacity>0)
      .map(el=>normalizedTitle(el.innerText)).filter(t=>labels.has(t)));
    if (repeated.size>=3 && repeated.size>=labels.size*.75) {
      designWarnings.push({type:'REPEATED_CHART_LABELS',severity:'WARN',target:path(svg),count:repeated.size,
        detail:'Avoid restating the legend as separate labels above the chart.'});
    }
    const title = normalizedTitle(svg.getAttribute('aria-label'));
    if (title.length < 2) continue;
    const heading = [...svg.querySelectorAll('text')].some(t =>
      !t.closest('[data-item-id]') && t.getBoundingClientRect().width > 0 &&
      css(t).visibility === 'visible' && clip(t).opacity > 0 && normalizedTitle(t.textContent) === title);
    if (heading && contentCandidates.some(el => !el.querySelector('svg') &&
        clip(el).opacity > 0 && normalizedTitle(el.innerText) === title)) {
      designWarnings.push({type:'DUPLICATE_CHART_TITLE',severity:'WARN',target:path(svg),
        detail:'Keep the embedded chart heading and remove the repeated HTML heading.'});
    }
  }

  // 9. Layout balance check (trailing dead bottom void on portrait canvases)
  let trailingVoidRatio = 0;
  if (canvasRect.height > canvasRect.width && canvasRect.height >= 1200) {
    let maxVisibleBottom = canvasRect.top;
    canvas.querySelectorAll('section, header, footer, main, article, h1, h2, p, img, svg').forEach((el) => {
      const style = window.getComputedStyle(el);
      if (style.display === 'none' || style.visibility === 'hidden' || parseFloat(style.opacity) === 0) return;
      if (style.position === 'absolute' && el.tagName === 'IMG' && el.getBoundingClientRect().height >= canvasRect.height * 0.85) return;
      const r = el.getBoundingClientRect();
      if (r.width > 12 && r.height > 12 && r.bottom <= canvasRect.bottom + 4) {
        if (r.bottom > maxVisibleBottom) maxVisibleBottom = r.bottom;
      }
    });
    textLeaves.forEach(({ rect: r }) => {
      if (r.width > 8 && r.height > 8 && r.bottom <= canvasRect.bottom + 4 && r.bottom > maxVisibleBottom) {
        maxVisibleBottom = r.bottom;
      }
    });
    const trailingVoidPx = Math.max(0, canvasRect.bottom - maxVisibleBottom);
    trailingVoidRatio = +(trailingVoidPx / canvasRect.height).toFixed(3);
    if (trailingVoidRatio > 0.2 && trailingVoidRatio <= 0.28) {
      designWarnings.push({type:"TRAILING_SPACE",severity:"WARN",target:".poster-canvas",
        gapPx:Math.round(trailingVoidPx),detail:"Enlarge the subject or give the main information more room."});
    }
    if (trailingVoidRatio > 0.28) {
      issues.push({
        type: 'LAYOUT_IMBALANCE',
        severity: 'WARN',
        target: '.poster-canvas',
        text: `trailingVoid=${Math.round(trailingVoidPx)}px (${Math.round(trailingVoidRatio * 100)}%)`,
        detail: `Bottom trailing whitespace is ${Math.round(trailingVoidRatio * 100)}% of canvas height (>28%); adjust vertical balance`
      });
    }
  }

  // 10. Readability floor check (flag tiny Chinese text < 13px on >= 1000px poster canvases)
  if (canvasRect.width >= 1000) {
    const tinyReported = new Set();
    textLeaves.forEach(({ el, text }) => {
      if (el.getAttribute('data-slot') === 'kicker' || el.closest('[data-allow-small="true"]')) return;
      if (!/[\\u4e00-\\u9fff]/.test(text)) return;
      const fs = parseFloat(window.getComputedStyle(el).fontSize || '0');
      if (fs > 0 && fs < 13 && !tinyReported.has(text)) {
        tinyReported.add(text);
        issues.push({
          type: 'FONT_TOO_SMALL',
          severity: 'WARN',
          target: el.tagName + (el.className ? '.' + String(el.className).trim().split(/\\s+/)[0] : ''),
          text,
          detail: `Chinese text rendered at ${Math.round(fs)}px on ${Math.round(canvasRect.width)}px canvas (<13px unreadable on mobile; recommend >=24px for labels, >=32px for body)`
        });
      }
    });

    // 11. Typographic hierarchy check (WEAK_HIERARCHY: headline too close in size to body)
    let maxH1 = 0;
    canvas.querySelectorAll('h1, .main-title, .hero-title, .h1-main, .h1-big, .sec-h1, .sec-main-h1').forEach((el) => {
      const st = window.getComputedStyle(el);
      if (st.display === 'none' || st.visibility === 'hidden') return;
      const fs = parseFloat(st.fontSize || '0');
      if (fs > maxH1) maxH1 = fs;
    });
    const bodySizes = [];
    textLeaves.forEach(({ el, text }) => {
      if (el.closest('h1, .main-title, .hero-title, .h1-main, .h1-big, .sec-h1, .sec-main-h1')) return;
      if (text.length < 6 || !/[\\u4e00-\\u9fff]/.test(text)) return;
      const fs = parseFloat(window.getComputedStyle(el).fontSize || '0');
      if (fs >= 14) bodySizes.push(fs);
    });
    if (maxH1 > 0 && maxH1 < 64 && bodySizes.length > 0) {
      bodySizes.sort((a, b) => a - b);
      const medBody = bodySizes[Math.floor(bodySizes.length / 2)];
      if (medBody > 0 && (maxH1 / medBody) < 1.65) {
        issues.push({
          type: 'WEAK_HIERARCHY',
          severity: 'WARN',
          target: 'h1',
          text: `H1=${Math.round(maxH1)}px / body=${Math.round(medBody)}px`,
          detail: `Headline/body font ratio is ${(maxH1 / medBody).toFixed(2)} (<1.65); enlarge main headline to >=76px for clear visual focus`
        });
      }
    }

    // 12. Hollow card check (HOLLOW_CARD: overly wide styled card with <14% visual content coverage)
    const hollowReported = [];
    canvas.querySelectorAll('section, article, div').forEach((el) => {
      if (el === canvas || el.classList.contains('poster-canvas') || el.closest('[data-allow-hollow="true"]')) return;
      const st = window.getComputedStyle(el);
      if (st.display === 'none' || st.visibility === 'hidden' || parseFloat(st.opacity) === 0) return;
      const bg = st.backgroundColor || '';
      if (!bg || bg === 'rgba(0, 0, 0, 0)' || bg === 'transparent') return;
      const br = parseFloat(st.borderRadius || '0');
      if (br < 8) return;
      const cr = el.getBoundingClientRect();
      if (cr.width < 600 || cr.height < 180 || cr.height > canvasRect.height * 0.45) return;
      // Skip wrapper containers that hold multiple sub-cards
      if (el.querySelectorAll('section, article').length >= 2) return;
      let contentArea = 0;
      el.querySelectorAll('img, svg').forEach((m) => {
        const mr = m.getBoundingClientRect();
        if (mr.width > 10 && mr.height > 10) contentArea += mr.width * mr.height;
      });
      textLeaves.forEach(({ el: tl, rect: tr }) => {
        if (el.contains(tl)) contentArea += tr.width * tr.height;
      });
      const ratio = contentArea / Math.max(1, cr.width * cr.height);
      if (contentArea > 0 && ratio < 0.14 && hollowReported.length < 2) {
        hollowReported.push(el);
        issues.push({
          type: 'HOLLOW_CARD',
          severity: 'WARN',
          target: el.tagName + (el.className ? '.' + String(el.className).trim().split(/\\s+/)[0] : ''),
          text: `${Math.round(cr.width)}x${Math.round(cr.height)}px (${Math.round(ratio * 100)}%)`,
          detail: `Card fills only ${Math.round(ratio * 100)}% with content (<14%); tighten card width, center layout, or add visual anchor`
        });
      }
    });
  }

  const renderedText = (canvas.innerText || '').replace(/[ \\t]+\\n/g, '\\n').replace(/\\n{3,}/g, '\\n\\n').trim();
  const errorCount = issues.filter(i => i.severity === 'ERROR').length;
  const warnCount = issues.filter(i => i.severity === 'WARN').length;

  return {
    canvasWidth: Math.round(canvasRect.width),
    canvasHeight: Math.round(canvasRect.height),
    scrollHeight: canvas.scrollHeight,
    trailingVoidRatio, largestGap, readability, designWarnings, colors, composition, paint,
    renderedText, exportTitle:exportTitle.slice(0,120),
    issueCount: issues.length,
    errorCount,
    warnCount,
    pass: errorCount === 0,
    issues
  };
}
"""


AGENDA_CHECK_JS = r"""
(expected) => {
  const canvas = document.querySelector('.poster-canvas');
  const groups = [...canvas.querySelectorAll('[data-agenda-item]')];
  const normalize = value => value.replace(/[！-～]/g, c => String.fromCharCode(c.charCodeAt(0) - 65248))
    .replace(/\s+/g, '').replace(/(\d:\d{2})[–—~](?=\d{1,2}:)/g, '$1-');
  function visible(el) {
    const range = document.createRange();
    range.selectNodeContents(el);
    const lines = [...range.getClientRects()].filter(r => r.width && r.height);
    if (!lines.length || el.children.length) return false;
    for (let node = el; node; node = node.parentElement) {
      const style = getComputedStyle(node);
      if (style.display === 'none' || style.visibility !== 'visible' || +style.opacity === 0 ||
          style.contentVisibility === 'hidden' || style.color === 'rgba(0, 0, 0, 0)') return false;
      const box = node.getBoundingClientRect();
      const clipX = node === canvas || style.overflowX !== 'visible';
      const clipY = node === canvas || style.overflowY !== 'visible';
      if (lines.some(r => (clipX && (r.left < box.left-1 || r.right > box.right+1)) ||
                          (clipY && (r.top < box.top-1 || r.bottom > box.bottom+1)))) return false;
      if (node === canvas) break;
    }
    return true;
  }
  const issues = [];
  let matched = 0;
  for (let i = 0; i < Math.max(expected.length, groups.length); i++) {
    const group = groups[i], row = expected[i];
    const nodes = group ? [...group.querySelectorAll('[data-agenda-field]')] : [];
    const bad = Object.keys(row || {}).filter(key => {
      const fields = nodes.filter(el => el.dataset.agendaField === key);
      return fields.length !== 1 || !visible(fields[0]) ||
        normalize(fields[0].innerText) !== normalize(row[key]);
    });
    if (!row || !group || bad.length || nodes.length !== Object.keys(row).length) {
      issues.push({type: 'AGENDA_MISMATCH', severity: 'ERROR', target: 'items['+i+']',
                   detail: 'Missing, hidden, extra or mismatched fields: ' + (bad.join(', ') || 'group')});
    } else matched++;
  }
  return {matched, required: expected.length, pass: !issues.length, issues};
}
"""


def find_local_browser() -> str | None:
    env_path = os.environ.get("PLAYWRIGHT_CHROMIUM_PATH")
    if env_path and os.path.exists(env_path):
        return env_path
    for p in BROWSER_CANDIDATES:
        if os.path.exists(p):
            return p
    return None


def scan_external_urls(html_path: Path) -> list[str]:
    content = html_path.read_text(encoding="utf-8")
    # A complete base64 font contains neither a URL scheme nor executable CSS.
    # Keep quotes, delimiters and all surrounding markup for the original scan.
    # Malformed encodings, non-font URIs and mixed content take the normal path.
    content = re.sub(r"""data:font/(?:woff2?|ttf|otf);base64,[a-zA-Z0-9+/]+={0,2}(?=["')])""",
                     "data:font/inline",content)
    # Strip inline data:image/svg+xml URIs before scanning so SVG namespaces never false-positive
    cleaned = re.sub(r'data:image/svg\+xml[^"\'\)\s>]*', '', content, flags=re.I)
    matches = re.findall(
        r'(?:src|href|url)\s*[\(=]\s*["\']?(https?://[^"\'\)\s>]+)',
        cleaned,
        flags=re.I,
    )
    svg_ns = ("w3.org/2000/svg", "w3.org/1999/xlink", "w3.org/2000/xmlns")
    return [m for m in matches if not any(ns in m.lower() for ns in svg_ns)]


def _export_share_jpg(p: Path, quality: int = 90) -> tuple[str | None, int | None, int | None, int | None]:
    try:
        from PIL import Image
    except ImportError:
        return None, None, None, None
    try:
        with Image.open(p) as im:
            pw, ph = im.size
            jpg_target = p.with_name(f"{p.stem}_share.jpg")
            im.convert("RGB").save(jpg_target, format="JPEG", quality=quality, optimize=True)
            return str(jpg_target), pw, ph, jpg_target.stat().st_size
    except Exception:
        return None, None, None, None


def _read_png_dims(p: Path) -> tuple[int | None, int | None]:
    try:
        from PIL import Image
        with Image.open(p) as im:
            return im.size
    except Exception:
        return None, None


@contextmanager
def browser_batch(chrome_args=None):
    """Share only the browser process. Every candidate gets an isolated context."""
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, executable_path=find_local_browser(),
                                     args=DEFAULT_CHROME_ARGS if chrome_args is None else chrome_args)
        try:
            yield browser
        finally:
            browser.close()


@contextmanager
def session_lock(folder):
    """OS releases the advisory lock if a worker exits mid-request."""
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / ".publish.lock").open("a+b") as stream:
        if os.name == "nt":
            import msvcrt
            if not stream.tell():
                stream.write(b"0")
                stream.flush()
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
        yield


def replace_bundle(files, deadline=None):
    """Under a session lock, stage copies on one volume and install the marker last."""
    folder = next(iter(files)).parent
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        staged = Path(temp)
        backups = []
        for idx, (dst, src) in enumerate(files.items()):
            shutil.copyfile(src, staged / str(idx))
        try:
            for idx, dst in enumerate(files):
                if deadline is not None and time.monotonic()>=deadline:
                    raise TimeoutError("PUBLISH_TIMEOUT")
                backup = staged / f"old_{idx}" if dst.exists() else None
                if backup:
                    shutil.copyfile(dst, backup)
                (staged / str(idx)).replace(dst)
                backups.append((dst, backup))
        except BaseException:
            for dst, backup in reversed(backups):
                if backup:
                    backup.replace(dst)
                else:
                    dst.unlink(missing_ok=True)
            raise


def file_digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024*1024), b""):
            h.update(chunk)
    return h.hexdigest()


def image_size(path, kind, *, root=None):
    with checked_raster(path, expected=kind, root=root) as im:
        im.load()
        return im.size


def export_names(title, task, rev):
    """Only the visible heading contributes user text. Never accept a destination path."""
    topic = re.sub(r"[^\w\u3400-\u9fff-]+", "_", str(title)).strip("_-")[:36].rstrip("_-")
    key = hashlib.sha256(str(task).encode()).hexdigest()[:8]
    stem = f"海报_{topic or '未命名'}_{key}_v{rev:02d}"
    return {"poster_final.png": stem+"_高清版.png", "poster_final_share.jpg": stem+"_群发版.jpg"}


def publish_revision(folder, task, rev, base, html, png, jpg, *, extra=None, deadline=None, title=""):
    """Local receipt. Callers pass immutable, session-owned revision files."""
    marker = folder / "delivery.json"
    sources = {"poster_final.png": png, "poster_final_share.jpg": jpg, "poster.html": html}
    for file in sources.values():
        if not file.resolve().is_relative_to(folder.resolve()):
            raise ValueError("FOREIGN_ASSET")
    size = image_size(png, "PNG", root=folder)
    if size != image_size(jpg, "JPEG", root=folder):
        raise ValueError("SIZE_MISMATCH")
    hashes = {k: file_digest(v) for k,v in sources.items()}
    with session_lock(folder), tempfile.TemporaryDirectory(dir=folder) as temp:
        previous = json.loads(marker.read_text(encoding="utf-8")) if marker.exists() else {}
        if any(file_digest(v)!=hashes[k] for k,v in sources.items()):
            raise ValueError("CANDIDATE_CHANGED")
        out = folder / "exports"
        if out.is_symlink() or (out.exists() and not out.is_dir()):
            raise ValueError("INVALID_EXPORT_DIRECTORY")
        names = export_names(title, task, rev)
        exports = [{"path": "exports/"+n, "source": k, "sha256": hashes[k]} for k,n in names.items()]
        if any((out/n).is_symlink() for n in names.values()):
            raise ValueError("INVALID_EXPORT_FILE")
        if previous.get("task") == task and previous.get("revision") == rev and previous.get("sha256") == hashes:
            if (all((folder/k).is_file() and file_digest(folder/k) == digest for k,digest in hashes.items())
                    and ("exports" not in previous or (previous["exports"] == exports and
                         all((out/n).is_file() and file_digest(out/n)==hashes[k] for k,n in names.items())))):
                return previous
            raise ValueError("RECEIPT_MISMATCH")
        if previous.get("revision", 0) != base or rev <= base or previous.get("task", task) != task:
            raise ValueError("STALE_REVISION")
        out.mkdir(exist_ok=True)
        receipt = dict(task=task, revision=rev, base_revision=base, sha256=hashes, pixels=list(size), exports=exports,
                       status="complete", files={k: v.relative_to(folder).as_posix() for k,v in sources.items()})
        temp_marker = Path(temp)/"delivery.json"
        temp_marker.write_text(json.dumps(receipt), encoding="utf-8")
        files = {folder/k:v for k,v in sources.items()}
        files.update({out/n:sources[k] for k,n in names.items()})
        files.update(extra or {})
        files[marker] = temp_marker
        if deadline is not None and time.monotonic() >= deadline:
            raise TimeoutError("PUBLISH_TIMEOUT")
        replace_bundle(files,deadline)
        return receipt


def sample_contrast(report, target, scale):
    """Use local samples only as a warning. Text and textures can contaminate the crop."""
    from PIL import Image
    colors = report.pop("colors", [])
    samples = [c for c in colors if "sample" in c]
    if samples:
        if __package__:
            from .color_extractor import _contrast_ratio
        else:
            from color_extractor import _contrast_ratio
        with Image.open(target) as im:
            for entry in samples:
                x,y,w,h,*fg = entry.pop("sample")
                values = []
                for xx in (.1,.5,.9):
                    for yy in (0,1):
                        pt = (min(im.width-1,max(0,int((x+w*xx)*scale))),
                              min(im.height-1,max(0,int((y+h*yy)*scale))))
                        values.append(_contrast_ratio(fg, im.getpixel(pt)[:3]))
                entry.update(ratio=round(sorted(values)[2],2), sampled=True)
    low = [row for row in colors if row["ratio"] < row["threshold"]]
    if report.get("readability"):
        report["designWarnings"].append(dict(type="MOBILE_TEXT_SIZE", severity="WARN",
            target=report["readability"][0]["target"], count=len(report["readability"])))
    report["contrast"] = {"checked":len(colors),"sampled":len(samples),"risks":low}
    if low:
        report["designWarnings"].append(dict(type="CONTRAST_RISK",severity="WARN",target=low[0]["target"],
            count=len(low),detail="Check local color contrast or use an opaque paired surface."))


def render_poster(html_path: Path, out_png: Path, scale: float = 2, auto_long: bool = False,
                  aspect: str | None = None, chrome_args: list[str] | None = None,
                  export_jpg: bool = False, jpg_quality: int = 90, agenda=None,
                  facts=None, asset_root=None, *, browser=None) -> dict:
    started = last = time.perf_counter()
    timings = {}
    phase = "preflight"

    def advance(name):
        nonlocal phase, last
        now = time.perf_counter()
        timings[phase] = timings.get(phase, 0) + round((now-last)*1000)
        phase, last = name, now

    def done(report):
        advance("done")
        report.update(elapsedMs=round((last-started)*1000), stageMs=timings)
        if report.get("reason") and not report["pass"]:
            report.setdefault("issues",[]).append(dict(type=report["reason"],severity="ERROR",
                target=report.get("failedStage","preflight"),detail="Check the failing stage before retrying"))
            report["issueCount"]=len(report["issues"])
            report["errorCount"]=sum(i.get("severity")=="ERROR" for i in report["issues"])
            report.setdefault("warnCount",0)
        return report

    if not math.isfinite(scale) or not 0 < scale <= 8:
        return done({"pass":False, "reason":"INVALID_SCALE"})
    if facts is not None:
        validate(facts)
        bindings = bind_assets(facts, asset_root or html_path.parent, facts.get("approved_derivatives"))
        if aspect and facts.get("aspect") and facts["aspect"] != aspect:
            return done({"pass":False, "reason":"CONFLICTING_ASPECT"})
        aspect = aspect or facts.get("aspect")
        auto_long = facts.get("allow_long", auto_long)
    if aspect and aspect not in ASPECT_PRESETS:
        return done({"pass":False, "reason":"INVALID_ASPECT"})
    fixed = ASPECT_PRESETS.get(aspect)
    vp_w, vp_h = fixed or (1920,1920)
    ext_urls = scan_external_urls(html_path)
    report = {"issues": [], "pass": False}

    def error(code, detail):
        report["issues"].append(dict(type=code, severity="ERROR", target=".poster-canvas", detail=detail))

    def counts():
        issues = report["issues"]
        report.update(issueCount=len(issues), errorCount=sum(i["severity"]=="ERROR" for i in issues),
                      warnCount=sum(i["severity"]=="WARN" for i in issues))
        report["pass"] = report["errorCount"] == 0

    out_png.parent.mkdir(parents=True, exist_ok=True)
    try:
        advance("startup")
        with (nullcontext(browser) if browser else browser_batch(chrome_args)) as engine, engine.new_context(
                viewport={"width":vp_w,"height":vp_h}, device_scale_factor=scale,
                service_workers="block") as context, tempfile.TemporaryDirectory(dir=out_png.parent) as temp:
            page = context.new_page()
            def block(route):
                if route.request.url not in ext_urls:
                    ext_urls.append(route.request.url)
                route.abort()
            page.route(re.compile("^https?://"), block)
            advance("load")
            page.goto(html_path.resolve().as_uri(), wait_until="load", timeout=20000)
            advance("resources")
            page.evaluate("""async () => {
              await document.fonts.ready;
              await Promise.all([...document.images].map(im=>im.decode().catch(()=>{})));
            }""")
            canvas = page.locator(".poster-canvas").first
            if not canvas.count():
                return done({"pass":False, "reason":"MISSING_CANVAS", "issues":[]})
            canvas.wait_for(state="visible",timeout=5000)
            rect = canvas.bounding_box()
            width, height = round(rect["width"]), round(rect["height"])
            if not (0 < width <= 8192 and 0 < height <= 32000 and width*height*scale**2 <= 100_000_000):
                return done({"pass":False,"reason":"CANVAS_SIZE_LIMIT","issues":[]})
            page.set_viewport_size({"width":width, "height":height})
            advance("dom")
            report = page.evaluate(DOM_INSPECTOR_JS)
            long_allowed = (auto_long and width == 1080 and height > width and
                            aspect in (None, "9:16","3:4"))
            expanded = False
            if long_allowed and any(i["type"]=="CANVAS_VERTICAL_OVERFLOW" for i in report["issues"]):
                desired = max(height, report["scrollHeight"])
                if desired * width * scale**2 <= 100_000_000 and desired <= 32000:
                    canvas.evaluate("""(el,h) => {
                      el.style.setProperty('min-height',h+'px','important');
                      el.style.setProperty('height','auto','important');
                    }""",desired)
                    page.set_viewport_size({"width":width, "height":desired})
                    report = page.evaluate(DOM_INSPECTOR_JS)
                    expanded = report["canvasHeight"] > height
                    if expanded:
                        report["issues"].append(dict(type="CANVAS_AUTO_EXPANDED",severity="INFO",
                            target=".poster-canvas",detail=f'{height}px -> {report["canvasHeight"]}px'))
            if agenda is not None:
                check = page.evaluate(AGENDA_CHECK_JS, agenda)
                errors = check.pop("issues")
                report["agenda"] = check
                report["issues"].extend(errors)
                report["issueCount"] += len(errors)
                report["errorCount"] += len(errors)
                report["pass"] = report["pass"] and check["pass"]
            if facts is not None:
                report["facts"], errors = check_facts(page, facts, bindings)
                report["issues"].extend(errors)
                report["issueCount"] += len(errors)
                report["errorCount"] += len(errors)
                if errors:
                    report["pass"] = False
            elif agenda is None:
                report["facts"] = {"status": "uncovered", "required": 0, "matched": 0}
            w,h = report["canvasWidth"], report["canvasHeight"]
            if fixed and (abs(w-fixed[0])>1 or (h < fixed[1]-1 if long_allowed else abs(h-fixed[1])>1)):
                error("ASPECT_MISMATCH", f"Expected {fixed}, got {w}x{h}. Reflow instead of stretching.")
            if w*h*scale**2 > 100_000_000 or h>32000:
                error("CANVAS_SIZE_LIMIT", "Reduce canvas size or export scale")
            if ext_urls:
                error("EXTERNAL_RESOURCE", "Use only packaged offline assets")
            report.update(externalUrlsBlocked=ext_urls, autoExpandedToLong=expanded, aspect=aspect,
                          scale=scale, browserUsed=find_local_browser() or "playwright-bundled")
            counts()
            if not report["pass"]:
                return done(report)
            advance("screenshot")
            target = Path(temp)/out_png.name
            canvas.screenshot(path=str(target), type="png", timeout=30000)
            pw, ph = image_size(target,"PNG",root=temp)
            sample_contrast(report,target,scale)
            target_w,target_h = (fixed[0],h if long_allowed else fixed[1]) if fixed else (w,h)
            if abs(pw-target_w*scale)>1 or abs(ph-target_h*scale)>1:
                error("EXPORT_SIZE_MISMATCH", f"Actual PNG {pw}x{ph} at {scale}x")
            report.update(pngWidth=pw,pngHeight=ph,pngBytes=target.stat().st_size)
            files = {out_png:target}
            if export_jpg:
                advance("jpg")
                jpg,_,_,size = _export_share_jpg(target,quality=jpg_quality)
                if not jpg or image_size(Path(jpg),"JPEG",root=temp) != (pw, ph):
                    error("JPG_VALIDATION_FAILED","Check JPEG encoder and dimensions")
                else:
                    dest=out_png.with_name(out_png.stem+"_share.jpg")
                    files[dest]=Path(jpg)
                    report.update(jpgPath=str(dest),jpgBytes=size,jpgWidth=pw,jpgHeight=ph)
            counts()
            if report["pass"]:
                advance("export")
                with session_lock(out_png.parent):
                    replace_bundle(files)
        return done(report)
    except Exception as exc:
        report.update({"pass":False,"reason":"RENDER_TIMEOUT" if isinstance(exc,PlaywrightTimeoutError)
                       else "RENDER_FAILED","failedStage":phase,"exception":type(exc).__name__})
        return done(report)


def stage_revision(folder, html, png, report, revision, base, previous):
    """Record a passed candidate without exposing it at any stable output path."""
    if not report.get("pass") or not report.get("jpgPath") or report.get("scale") != 2:
        raise ValueError("INVALID_CANDIDATE")
    if revision <= base or previous.get("revision",0) != base:
        raise ValueError("STALE_REVISION")
    paths=[html.resolve(),png.resolve(),Path(report["jpgPath"]).resolve()]
    if any(not p.is_relative_to(folder) for p in paths):
        raise ValueError("FOREIGN_ASSET")
    state=dict(task=previous.get("task",uuid.uuid4().hex),revision=revision,base_revision=base,
               files=[p.relative_to(folder).as_posix() for p in paths],digests=[file_digest(p) for p in paths],
               title=report.get("exportTitle",""), hard_pass=True,aspect=report.get("aspect"),pixels=[report["pngWidth"],report["pngHeight"]])
    if "layout" in report:
        state["layout"]=report["layout"]
    record=folder/f"candidate_v{revision}.json"
    with record.open("x", encoding="utf-8") as stream:
        json.dump(state,stream)
    return record.name


def promote(record):
    folder=record.resolve().parent
    state=json.loads(record.read_text(encoding="utf-8"))
    paths=[folder/name for name in state["files"]]
    if len(paths)!=3 or [p.suffix.lower() for p in paths]!=[".html",".png",".jpg"]:
        raise ValueError("INVALID_CANDIDATE")
    if not state["hard_pass"] or any(not p.resolve().is_relative_to(folder) for p in paths):
        raise ValueError("INVALID_CANDIDATE")
    if [file_digest(p) for p in paths]!=state["digests"]:
        raise ValueError("CANDIDATE_CHANGED")
    return publish_revision(folder,state["task"],state["revision"],state["base_revision"],*paths,
                            title=state.get("title",""), extra={folder/"poster_state.json":record})


def main():
    if sys.argv[1:2]==["publish"]:
        promote_parser=argparse.ArgumentParser(description="Promote a checked @2x candidate, no redraw")
        promote_parser.add_argument("record",type=Path)
        try:
            print(json.dumps(promote(promote_parser.parse_args(sys.argv[2:]).record)))
        except (OSError,ValueError,KeyError,TypeError):
            print(json.dumps({"pass":False,"reason":"INVALID_OR_STALE_CANDIDATE"}))
            sys.exit(2)
        return
    parser = argparse.ArgumentParser(description="Offline Poster Renderer & 5D DOM Inspector")
    parser.add_argument("html", type=Path, help="Input self-contained HTML file")
    parser.add_argument("output", type=Path, help="Output PNG file path")
    parser.add_argument("--scale", type=float, default=2, help="Device scale factor (default: 2)")
    parser.add_argument("--auto-long", action="store_true", help="Auto-expand canvas height on vertical overflow")
    parser.add_argument("--aspect", choices=list(ASPECT_PRESETS.keys()), default=None, help="Optional aspect ratio preset")
    parser.add_argument("--stage",nargs=2,type=int,metavar=("REV","BASE"),help="Record candidate for later publish. Requires @2x --jpg and a unique output path.")
    parser.add_argument("--chrome-args", default=None, help="Comma-separated Chromium launch args override")
    parser.add_argument("--jpg", action="store_true", help="Also export compressed share JPG (<stem>_share.jpg) for chat groups")
    parser.add_argument("--jpg-quality", type=int, default=90, help="Share JPG quality (default: 90)")
    parser.add_argument("--facts", type=Path, help="Frozen source requirements JSON or short plain-text brief")
    args = parser.parse_args()

    custom_args = [a.strip() for a in args.chrome_args.split(",") if a.strip()] if args.chrome_args else None
    try:
        facts = read_facts(args.facts) if args.facts else None
        args.output.parent.mkdir(parents=True, exist_ok=True)
        if args.stage:
            folder=args.html.resolve().parent
            marker=folder/"delivery.json"
            previous=json.loads(marker.read_text(encoding="utf-8")) if marker.exists() else {}
            if (args.output.exists() or args.output.resolve().parent!=folder or args.output.name=="poster_final.png"
                or args.stage[1]!=previous.get("revision",0) or args.stage[0]<=args.stage[1]
                or not args.jpg or args.scale!=2):
                print(json.dumps({"pass":False,"reason":"INVALID_STAGE_OR_BASE"}))
                sys.exit(2)
        res = render_poster(
            args.html, args.output, scale=args.scale, auto_long=args.auto_long,
            aspect=args.aspect, chrome_args=custom_args, export_jpg=args.jpg,
            jpg_quality=args.jpg_quality, facts=facts,
            asset_root=args.facts.parent if args.facts else None,
        )
        if args.stage:
            if res["pass"]:
                res["record"]=stage_revision(folder,args.html,args.output,res,*args.stage,previous)
            (folder/f"dom_{args.stage[0]}.json").write_text(json.dumps(res,ensure_ascii=False),encoding="utf-8")
    except (ValueError, OSError) as exc:
        res = {"pass": False, "reason": "INVALID_FACTS" if isinstance(exc, ValueError) else "FILE_ERROR"}
    print(json.dumps(res, ensure_ascii=False, indent=2))
    sys.exit(0 if res["pass"] else 2)


if __name__ == "__main__":
    main()
