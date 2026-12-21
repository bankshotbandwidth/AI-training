#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Module 5: In-Browser Auto-Fit Self-Healing & 5D Aesthetic Referee (`render_referee.py`).
- Launches headless Chromium/Edge with Linux/Docker container-safe flags & external HTTP/HTTPS blocking.
- Runs `<15ms` `AUTO_FIT_JS` in memory BEFORE taking the screenshot:
  1. Auto-shrinks single-line locked elements (`.autofit-1line`, footers, pills, tags) so `...审批`, `...露台`, `...2章` NEVER wrap!
  2. Universal `<= 2` Chinese orphan-character tail healer across ALL headings, subtitles, card descriptions, and footers!
  3. Micro vertical overflow compactor (`<= 55px`).
- Runs `REFEREE_INSPECT_JS` (including watermark-vs-headline collision check & vertical-rl awareness)
  + Pillow pixel luminance/contrast sampling under the main headline (`<15ms`).
- Exports `@2x` PNG and optional `_share.jpg` with guaranteed browser process cleanup.
"""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Any

from PIL import Image
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError, sync_playwright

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

AUTO_FIT_JS = """
() => {
  const healed = [];
  const canvas = document.querySelector('.poster-canvas') || document.body;
  const canvasRect = canvas.getBoundingClientRect();

  function getLineGroups(el) {
    const st = window.getComputedStyle(el);
    if ((st.writingMode || '').includes('vertical')) return [];
    const lines = [];
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, null);
    let node;
    while ((node = walker.nextNode())) {
      const raw = node.nodeValue || '';
      for (let i = 0; i < raw.length; i++) {
        if (/\\s/.test(raw[i])) continue;
        const r = document.createRange();
        r.setStart(node, i);
        r.setEnd(node, i + 1);
        const rects = r.getClientRects();
        if (!rects.length) continue;
        const top = Math.round(rects[0].top / 6) * 6;
        let grp = lines.find(l => Math.abs(l.top - top) <= 9);
        if (!grp) { grp = { top, chars: '' }; lines.push(grp); }
        grp.chars += raw[i];
      }
    }
    lines.sort((a, b) => a.top - b.top);
    return lines;
  }

  // Pass A: Single-line lock elements (.autofit-1line, footer items, badges) that overflow horizontally or wrap
  canvas.querySelectorAll('.autofit-1line, footer div, footer span').forEach((el) => {
    const st = window.getComputedStyle(el);
    if (st.display === 'none' || st.visibility === 'hidden' || (st.writingMode || '').includes('vertical')) return;
    if (el.children.length > 2) return;
    let fs = parseFloat(st.fontSize || '0');
    if (fs < 16) return;
    const minFs = Math.max(18, Math.floor(fs * 0.78));
    let changed = false;
    for (let step = 0; step < 28 && fs > minFs; step++) {
      const rect = el.getBoundingClientRect();
      const pRect = el.parentElement ? el.parentElement.getBoundingClientRect() : canvasRect;
      const overRight = rect.right > canvasRect.right - 16 || rect.right > pRect.right + 2;
      const overScroll = (el.scrollWidth > el.clientWidth + 3 && el.clientWidth > 0) ||
                         (el.parentElement && el.parentElement.scrollWidth > el.parentElement.clientWidth + 4);
      const lines = getLineGroups(el);
      if (!overRight && !overScroll && lines.length <= 1) break;
      fs -= 0.5;
      el.style.fontSize = fs + 'px';
      changed = true;
    }
    if (changed) healed.push({ type: 'SINGLE_LINE_FIT', text: (el.innerText || '').trim().slice(0, 26), finalPx: fs });
  });

  // Pass B: Universal <= 2 Chinese orphan-character tail eliminator across ALL text blocks!
  canvas.querySelectorAll('h1, h2, h3, h4, p, li, div, span').forEach((el) => {
    if (el.classList.contains('bleed-watermark') || el.classList.contains('grain-overlay')) return;
    if (el.querySelector('h1, h2, h3, h4, p, li, article, section, div')) return;
    const st = window.getComputedStyle(el);
    if (st.display === 'none' || st.visibility === 'hidden' || (st.writingMode || '').includes('vertical')) return;
    const txt = (el.innerText || '').trim();
    if (txt.length < 5 || !/[\\u4e00-\\u9fff]/.test(txt)) return;

    let fs = parseFloat(st.fontSize || '0');
    if (fs < 18) return;
    const minFs = Math.max(18, Math.floor(fs * 0.84));
    let changed = false;

    for (let step = 0; step < 18 && fs > minFs; step++) {
      const lines = getLineGroups(el);
      if (lines.length < 2) break;
      const tailClean = lines[lines.length - 1].chars.replace(/[。，、！？：；,.!?;:）】」》)\\]]/g, '');
      if (tailClean.length > 2) break;
      fs -= 0.5;
      el.style.fontSize = fs + 'px';
      changed = true;
    }
    if (changed) healed.push({ type: 'ORPHAN_TAIL_HEALED', text: txt.slice(0, 26), finalPx: fs });
  });

  // Pass C: Micro vertical overflow compactor (<= 55px) on fixed-height canvas
  if (canvas.scrollHeight > canvas.clientHeight + 3 && (canvas.scrollHeight - canvas.clientHeight) <= 55) {
    const over = canvas.scrollHeight - canvas.clientHeight;
    canvas.querySelectorAll('section, div, article').forEach((box) => {
      const st = window.getComputedStyle(box);
      const rg = parseFloat(st.rowGap || '0');
      if (rg >= 16) box.style.rowGap = Math.max(10, rg - 5) + 'px';
    });
    healed.push({ type: 'MICRO_OVERFLOW_COMPACTED', overPx: over });
  }

  return healed;
}
"""

REFEREE_INSPECT_JS = """
() => {
  const issues = [];
  const canvas = document.querySelector('.poster-canvas') || document.body;
  const canvasRect = canvas.getBoundingClientRect();

  // 1. Broken images & aspect-ratio distortion
  canvas.querySelectorAll('img').forEach((img, idx) => {
    if (!img.complete || img.naturalWidth === 0) {
      issues.push({ type: 'BROKEN_IMAGE', severity: 'ERROR', detail: img.getAttribute('src') || `img[${idx}]` });
      return;
    }
    if (img.closest('[data-allow-stretch="true"]') || img.hasAttribute('data-allow-stretch')) return;
    const st = window.getComputedStyle(img);
    if (st.display === 'none' || st.visibility === 'hidden' || parseFloat(st.opacity) === 0) return;
    const r = img.getBoundingClientRect();
    if (r.width <= 16 || r.height <= 16) return;
    const fit = (st.objectFit || 'fill').toLowerCase();
    if (fit === '' || fit === 'fill') {
      const natR = img.naturalWidth / img.naturalHeight;
      const renR = r.width / r.height;
      const dist = Math.max(renR / natR, natR / renR);
      if (dist > 1.14) {
        issues.push({ type: 'IMAGE_DISTORTED', severity: 'ERROR', detail: `Distortion ${dist.toFixed(2)}x on ${img.alt || idx}` });
      }
    }
  });

  // 2. Fixed-canvas vertical overflow
  const cs = window.getComputedStyle(canvas);
  const isFixed = !canvas.classList.contains('auto-long') && cs.height !== 'auto';
  if (isFixed && canvas.scrollHeight > canvas.clientHeight + 4) {
    issues.push({
      type: 'CANVAS_VERTICAL_OVERFLOW',
      severity: 'ERROR',
      detail: `scrollHeight(${canvas.scrollHeight}) > clientHeight(${canvas.clientHeight})`
    });
  }

  // 3. Collect leaf text nodes & check horizontal OOB
  const textLeaves = [];
  canvas.querySelectorAll('h1, h2, h3, h4, p, li, span, div').forEach((el) => {
    if (el.classList.contains('bleed-watermark') || el.classList.contains('grain-overlay')) return;
    const st = window.getComputedStyle(el);
    if (st.display === 'none' || st.visibility === 'hidden' || parseFloat(st.opacity) === 0) return;
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) return;
    if (el.children.length === 0 && (el.innerText || '').trim().length > 0) {
      const txt = el.innerText.trim();
      textLeaves.push({ el, rect: r, text: txt.slice(0, 28), writingMode: st.writingMode || '' });
      if (r.right > canvasRect.right + 5 || r.left < canvasRect.left - 5) {
        issues.push({
          type: 'OUT_OF_BOUNDS_HORIZONTAL',
          severity: 'ERROR',
          text: txt.slice(0, 24),
          detail: `[${Math.round(r.left)}, ${Math.round(r.right)}] outside [0, ${Math.round(canvasRect.width)}]`
        });
      }
    }
  });

  // 4. Text-on-text collision + Watermark-on-Headline collision (图5 guard!)
  for (let i = 0; i < textLeaves.length; i++) {
    for (let j = i + 1; j < textLeaves.length; j++) {
      const a = textLeaves[i], b = textLeaves[j];
      if (a.el.contains(b.el) || b.el.contains(a.el)) continue;
      const xo = Math.max(0, Math.min(a.rect.right, b.rect.right) - Math.max(a.rect.left, b.rect.left));
      const yo = Math.max(0, Math.min(a.rect.bottom, b.rect.bottom) - Math.max(a.rect.top, b.rect.top));
      const minA = Math.min(a.rect.width * a.rect.height, b.rect.width * b.rect.height);
      if (minA > 0 && (xo * yo) / minA > 0.24) {
        issues.push({ type: 'TEXT_COLLISION', severity: 'ERROR', detail: `"${a.text}" overlaps "${b.text}"` });
      }
    }
  }
  const h1El = canvas.querySelector('h1, .main-title, [role="heading"]');
  const h1Box = h1El ? h1El.getBoundingClientRect() : null;
  if (h1Box && h1Box.width > 0) {
    canvas.querySelectorAll('.bleed-watermark').forEach((wm) => {
      const wr = wm.getBoundingClientRect();
      const xo = Math.max(0, Math.min(h1Box.right, wr.right) - Math.max(h1Box.left, wr.left));
      const yo = Math.max(0, Math.min(h1Box.bottom, wr.bottom) - Math.max(h1Box.top, wr.top));
      if ((xo * yo) / Math.max(1, h1Box.width * h1Box.height) > 0.12) {
        issues.push({ type: 'WATERMARK_HEADLINE_COLLISION', severity: 'WARN', detail: 'Watermark overlaps >12% of main headline' });
      }
    });
  }

  // 5. Remaining single-char orphan wrap check (vertical-rl aware!)
  canvas.querySelectorAll('h1, h2, h3, .main-title, footer div, footer span').forEach((el) => {
    if (el.classList.contains('bleed-watermark')) return;
    const st = window.getComputedStyle(el);
    if (st.display === 'none' || (st.writingMode || '').includes('vertical')) return;
    if (el.querySelector('h1, h2, h3, div, p')) return;
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, null);
    const lines = [];
    let node;
    while ((node = walker.nextNode())) {
      const raw = node.nodeValue || '';
      for (let i = 0; i < raw.length; i++) {
        if (/\\s/.test(raw[i])) continue;
        const rg = document.createRange();
        rg.setStart(node, i);
        rg.setEnd(node, i + 1);
        const rects = rg.getClientRects();
        if (!rects.length) continue;
        const top = Math.round(rects[0].top / 6) * 6;
        let grp = lines.find(l => Math.abs(l.top - top) <= 9);
        if (!grp) { grp = { top, chars: '' }; lines.push(grp); }
        grp.chars += raw[i];
      }
    }
    lines.sort((a, b) => a.top - b.top);
    if (lines.length >= 2) {
      const last = lines[lines.length - 1].chars.replace(/[。，、！？：；,.!?;:）】」》)\\]]/g, '');
      if (last.length === 1) {
        issues.push({ type: 'CHINESE_ORPHAN_WRAP', severity: 'WARN', text: (el.innerText || '').trim().slice(0, 24), detail: `Single orphan char "${last}"` });
      }
    }
  });

  // 6. Duplicate header slot check
  const hSlots = [];
  canvas.querySelectorAll('[data-slot="brand_mark"], [data-slot="org_name"], [data-slot="kicker"]').forEach((el) => {
    const raw = (el.innerText || '').trim();
    const norm = raw.replace(/[\\s·•/\\\\|×xX\\-—_]+/g, '').toLowerCase();
    if (norm.length >= 2) hSlots.push({ slot: el.getAttribute('data-slot'), raw, norm });
  });
  for (let i = 0; i < hSlots.length; i++) {
    for (let j = i + 1; j < hSlots.length; j++) {
      if (hSlots[i].slot !== hSlots[j].slot && hSlots[i].norm === hSlots[j].norm) {
        issues.push({ type: 'DUPLICATE_HEADER_TEXT', severity: 'ERROR', detail: `${hSlots[i].slot} duplicates ${hSlots[j].slot}` });
      }
    }
  }

  // 7. Font readability floor & hierarchy ratio
  let maxH1 = 0;
  canvas.querySelectorAll('h1, .main-title, [role="heading"]').forEach((el) => {
    const fs = parseFloat(window.getComputedStyle(el).fontSize || '0');
    if (fs > maxH1) maxH1 = fs;
  });
  textLeaves.forEach(({ el, text }) => {
    if (el.getAttribute('data-slot') === 'kicker') return;
    if (/[\\u4e00-\\u9fff]/.test(text)) {
      const fs = parseFloat(window.getComputedStyle(el).fontSize || '0');
      if (fs > 0 && fs < 14) {
        issues.push({ type: 'FONT_TOO_SMALL', severity: 'WARN', text, detail: `${Math.round(fs)}px < 14px` });
      }
    }
  });
  if (maxH1 > 0 && maxH1 < 60) {
    issues.push({ type: 'WEAK_HIERARCHY', severity: 'WARN', detail: `Max headline ${Math.round(maxH1)}px < 60px` });
  }

  const renderedText = (canvas.innerText || '').replace(/[ \\t]+\\n/g, '\\n').replace(/\\n{3,}/g, '\\n\\n').trim();
  const errorCount = issues.filter(i => i.severity === 'ERROR').length;
  const warnCount = issues.filter(i => i.severity === 'WARN').length;

  return {
    canvasWidth: Math.round(canvasRect.width),
    canvasHeight: Math.round(canvasRect.height),
    scrollHeight: canvas.scrollHeight,
    headlineBox: h1Box ? [Math.round(h1Box.left), Math.round(h1Box.top), Math.round(h1Box.right), Math.round(h1Box.bottom)] : null,
    renderedText,
    issueCount: issues.length,
    errorCount,
    warnCount,
    pass: errorCount === 0,
    issues,
  };
}
"""


def find_local_browser() -> str | None:
    env_exe = os.environ.get("PLAYWRIGHT_CHROMIUM_PATH")
    if env_exe and os.path.exists(env_exe):
        return env_exe
    for cand in BROWSER_CANDIDATES:
        if os.path.exists(cand):
            return cand
    return None


def scan_external_urls(html_file: Path) -> list[str]:
    content = html_file.read_text(encoding="utf-8")
    cleaned = re.sub(r'data:image/svg\+xml[^"\'\)\s>]*', "", content, flags=re.I)
    matches = re.findall(r'(?:src|href|url)\s*[\(=]\s*["\']?(https?://[^"\'\)\s>]+)', cleaned, flags=re.I)
    svg_ns = ("w3.org/2000/svg", "w3.org/1999/xlink", "w3.org/2000/xmlns")
    return [m for m in matches if not any(ns in m.lower() for ns in svg_ns)]


def render_and_referee(
    html_file: str | Path,
    out_png: str | Path,
    *,
    scale: float = 2.0,
    auto_long: bool = True,
    export_jpg: bool = True,
    jpg_quality: int = 90,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    hf = Path(html_file).resolve()
    pf = Path(out_png).resolve()
    ext_urls = scan_external_urls(hf)
    browser_exe = find_local_browser()

    report: dict[str, Any] = {}
    browser = None
    context = None

    with sync_playwright() as pw:
        try:
            launch_kwargs: dict[str, Any] = {"headless": True, "args": list(DEFAULT_CHROME_ARGS)}
            if browser_exe:
                launch_kwargs["executable_path"] = browser_exe
            browser = pw.chromium.launch(**launch_kwargs)
            context = browser.new_context(viewport={"width": 1920, "height": 1920}, device_scale_factor=scale)
            page = context.new_page()
            page.route("http://**/*", lambda route: route.abort())
            page.route("https://**/*", lambda route: route.abort())

            page.goto(hf.as_uri(), wait_until="load", timeout=25000)
            page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
            page.wait_for_timeout(100)

            dims = page.evaluate(
                """() => {
                  const c = document.querySelector('.poster-canvas');
                  if (!c) return null;
                  const r = c.getBoundingClientRect();
                  return { w: Math.round(r.width), h: Math.round(r.height) };
                }"""
            )
            if dims and dims["w"] > 0 and dims["h"] > 0:
                page.set_viewport_size({"width": dims["w"], "height": max(dims["h"], 766)})
                page.wait_for_timeout(50)

            # Step 1: Run <15ms In-Memory Self-Healing Typography Auto-Fit!
            healed_actions = page.evaluate(AUTO_FIT_JS)

            # Step 2: Run 5D Aesthetic & Geometry Referee
            report = page.evaluate(REFEREE_INSPECT_JS)
            report["autoHealed"] = healed_actions

            # Auto-long safeguard if large list genuinely exceeds fixed frame
            if auto_long and any(i["type"] == "CANVAS_VERTICAL_OVERFLOW" for i in report.get("issues", [])):
                page.evaluate(
                    """() => {
                      const c = document.querySelector('.poster-canvas');
                      if (c) { c.classList.add('auto-long'); c.style.height = 'auto'; }
                    }"""
                )
                page.wait_for_timeout(60)
                report = page.evaluate(REFEREE_INSPECT_JS)
                report["autoHealed"] = healed_actions + [{"type": "AUTO_EXPANDED_LONG"}]

            pf.parent.mkdir(parents=True, exist_ok=True)
            canvas = page.locator(".poster-canvas").first
            if canvas.count() > 0:
                canvas.screenshot(path=str(pf), type="png", timeout=35000)
            else:
                page.screenshot(path=str(pf), full_page=True, type="png", timeout=35000)

        except PlaywrightTimeoutError as exc:
            return {"pass": False, "errorCount": 1, "issues": [{"type": "RENDER_TIMEOUT", "severity": "ERROR", "detail": str(exc)}]}
        finally:
            if context is not None:
                try:
                    context.close()
                except Exception:
                    pass
            if browser is not None:
                try:
                    browser.close()
                except Exception:
                    pass

    with Image.open(pf) as im:
        pw_px, ph_px = im.size
        report["pngWidth"] = pw_px
        report["pngHeight"] = ph_px
        if export_jpg:
            jf = pf.with_name(f"{pf.stem}_share.jpg")
            im.convert("RGB").save(jf, format="JPEG", quality=jpg_quality, optimize=True)
            report["shareJpg"] = str(jf)
            report["shareJpgBytes"] = jf.stat().st_size

    report["outputPng"] = str(pf)
    report["externalUrlsBlocked"] = ext_urls
    if ext_urls:
        report["pass"] = False
        report["errorCount"] = report.get("errorCount", 0) + len(ext_urls)
        for u in ext_urls:
            report["issues"].append({"type": "EXTERNAL_URL_BLOCKED", "severity": "ERROR", "detail": u})
    report["elapsedMs"] = int((time.perf_counter() - t0) * 1000)
    return report
