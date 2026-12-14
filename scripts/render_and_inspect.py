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
import json
import os
import re
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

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
  const issues = [];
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
  if (isFixed && canvas.scrollHeight > canvas.clientHeight + 4) {
    const overPx = canvas.scrollHeight - canvas.clientHeight;
    const hint = overPx <= 25 ? ` (仅超出 ${overPx}px，微调对应区块 padding/gap 即可修正)` : '';
    issues.push({
      type: 'CANVAS_VERTICAL_OVERFLOW',
      severity: 'ERROR',
      target: '.poster-canvas',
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
        detail: `scrollHeight(${el.scrollHeight}) > clientHeight(${el.clientHeight})`
      });
    }

    if (el.children.length === 0 && (el.innerText || '').trim().length > 0) {
      textLeaves.push({ el, rect, text: el.innerText.trim().slice(0, 24) });
      if (rect.right > canvasRect.right + 4 || rect.left < canvasRect.left - 4) {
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

  // 4. Text-on-text collision
  for (let i = 0; i < textLeaves.length; i++) {
    for (let j = i + 1; j < textLeaves.length; j++) {
      const a = textLeaves[i], b = textLeaves[j];
      if (a.el.contains(b.el) || b.el.contains(a.el)) continue;
      const xOverlap = Math.max(0, Math.min(a.rect.right, b.rect.right) - Math.max(a.rect.left, b.rect.left));
      const yOverlap = Math.max(0, Math.min(a.rect.bottom, b.rect.bottom) - Math.max(a.rect.top, b.rect.top));
      const minArea = Math.min(a.rect.width * a.rect.height, b.rect.width * b.rect.height);
      if (minArea > 0 && (xOverlap * yOverlap) / minArea > 0.25) {
        issues.push({
          type: 'TEXT_COLLISION',
          severity: 'ERROR',
          detail: `"${a.text}" overlaps with "${b.text}"`
        });
      }
    }
  }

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
      // Group characters by rendered line top coordinate
      const lines = [];
      for (let i = 0; i < raw.length; i++) {
        if (/\\s/.test(raw[i])) continue;
        const range = document.createRange();
        range.setStart(node, i);
        range.setEnd(node, i + 1);
        const rects = range.getClientRects();
        if (!rects.length) continue;
        const top = Math.round(rects[0].top / 6) * 6;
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
    if (el.hasAttribute('data-slot')) return false;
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
    trailingVoidRatio,
    renderedText,
    issueCount: issues.length,
    errorCount,
    warnCount,
    pass: errorCount === 0,
    issues
  };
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
    # Strip inline data:image/svg+xml URIs before scanning so SVG namespaces never false-positive
    cleaned = re.sub(r'data:image/svg\+xml[^"\'\)\s>]*', '', content, flags=re.I)
    matches = re.findall(
        r'(?:src|href|url)\s*[\(=]\s*["\']?(https?://[^"\'\)\s>]+)',
        cleaned,
        flags=re.I,
    )
    svg_ns = ("w3.org/2000/svg", "w3.org/1999/xlink", "w3.org/2000/xmlns")
    return [m for m in matches if not any(ns in m.lower() for ns in svg_ns)]


ASPECT_PRESETS = {
    "9:16": (1080, 1920),
    "3:4": (1080, 1440),
    "16:9": (1920, 1080),
    "1:1": (1080, 1080),
    "2.35:1": (1800, 766),
}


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


def render_poster(
    html_path: Path,
    out_png: Path,
    scale: float = 2,
    auto_long: bool = False,
    aspect: str | None = None,
    chrome_args: list[str] | None = None,
    export_jpg: bool = False,
    jpg_quality: int = 90,
) -> dict:
    t0 = time.perf_counter()
    ext_urls = scan_external_urls(html_path)
    browser_exe = find_local_browser()
    vp_w, vp_h = ASPECT_PRESETS.get(aspect, (1920, 1920))
    launch_args = list(DEFAULT_CHROME_ARGS) if chrome_args is None else list(chrome_args)

    report: dict = {}
    browser = None
    context = None
    with sync_playwright() as p:
        try:
            launch_kwargs = {"headless": True, "args": launch_args}
            if browser_exe:
                launch_kwargs["executable_path"] = browser_exe
            browser = p.chromium.launch(**launch_kwargs)
            context = browser.new_context(
                viewport={"width": vp_w, "height": vp_h},
                device_scale_factor=scale,
            )
            page = context.new_page()
            page.route("http://**/*", lambda route: route.abort())
            page.route("https://**/*", lambda route: route.abort())

            page.goto(html_path.resolve().as_uri(), wait_until="load")
            page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
            page.wait_for_timeout(140)

            # Auto-align viewport width to the actual .poster-canvas CSS width (supports 1080, 1800, 1920)
            dims = page.evaluate("""
            () => {
              const c = document.querySelector('.poster-canvas');
              if (!c) return null;
              const r = c.getBoundingClientRect();
              return { w: Math.round(r.width), h: Math.round(r.height) };
            }
            """)
            if dims and dims["w"] > 0 and dims["h"] > 0:
                page.set_viewport_size({"width": dims["w"], "height": max(dims["h"], 766)})
                page.wait_for_timeout(60)

            report = page.evaluate(DOM_INSPECTOR_JS)

            # Optional auto-long safeguard: expand fixed canvas vertically if content overflows
            auto_expanded = False
            orig_height = report.get("canvasHeight", 0)
            if auto_long and any(i["type"] == "CANVAS_VERTICAL_OVERFLOW" for i in report["issues"]):
                page.evaluate("""
                () => {
                  const c = document.querySelector('.poster-canvas');
                  if (c) {
                    c.classList.remove('fixed-9-16', 'fixed-3-4');
                    c.classList.add('auto-long');
                    c.style.height = 'auto';
                    c.style.minHeight = '1920px';
                  }
                }
                """)
                page.wait_for_timeout(80)
                report = page.evaluate(DOM_INSPECTOR_JS)
                auto_expanded = True
                new_h = report.get("canvasHeight", 0)
                if new_h > orig_height:
                    ratio_str = f"{report.get('canvasWidth', 1080)}:{new_h}"
                    report["issues"].append({
                        "type": "CANVAS_AUTO_EXPANDED",
                        "severity": "WARN",
                        "target": ".poster-canvas",
                        "text": f"{orig_height}px -> {new_h}px (+{new_h - orig_height}px)",
                        "detail": f"--auto-long expanded canvas height from {orig_height}px to {new_h}px ({ratio_str}); verify aspect ratio or tighten spacing if fixed ratio is desired"
                    })
                    report["issueCount"] = len(report["issues"])
                    report["warnCount"] = sum(1 for i in report["issues"] if i["severity"] == "WARN")

            report["externalUrlsBlocked"] = ext_urls
            report["autoExpandedToLong"] = auto_expanded
            report["browserUsed"] = browser_exe or "playwright-bundled"
            if ext_urls:
                report["pass"] = False

            canvas = page.locator(".poster-canvas").first
            out_png.parent.mkdir(parents=True, exist_ok=True)
            if canvas.count() > 0:
                canvas.wait_for(state="visible", timeout=10000)
                canvas.scroll_into_view_if_needed(timeout=5000)
                canvas.screenshot(path=str(out_png), type="png", timeout=45000)
            else:
                page.screenshot(path=str(out_png), full_page=True, type="png", timeout=45000)
        except PlaywrightTimeoutError as exc:
            return {
                "pass": False,
                "reason": "RENDER_TIMEOUT",
                "message": f"Chromium render/screenshot timed out: {exc}. Check Linux container /dev/shm size, PLAYWRIGHT_CHROMIUM_PATH, or --chrome-args.",
                "browserUsed": browser_exe or "playwright-bundled",
                "externalUrlsBlocked": ext_urls,
                "domReport": report or None,
                "elapsedMs": int((time.perf_counter() - t0) * 1000),
            }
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

    if out_png.exists():
        report["pngBytes"] = out_png.stat().st_size
        if export_jpg:
            jpg_path, pw, ph, jpg_bytes = _export_share_jpg(out_png, quality=jpg_quality)
            report["pngWidth"] = pw
            report["pngHeight"] = ph
            if jpg_path:
                report["jpgPath"] = jpg_path
                report["jpgBytes"] = jpg_bytes
        else:
            pw, ph = _read_png_dims(out_png)
            report["pngWidth"] = pw
            report["pngHeight"] = ph

    report["elapsedMs"] = int((time.perf_counter() - t0) * 1000)
    return report


def main():
    parser = argparse.ArgumentParser(description="Offline Poster Renderer & 5D DOM Inspector")
    parser.add_argument("html", type=Path, help="Input self-contained HTML file")
    parser.add_argument("output", type=Path, help="Output PNG file path")
    parser.add_argument("--scale", type=float, default=2, help="Device scale factor (default: 2)")
    parser.add_argument("--auto-long", action="store_true", help="Auto-expand canvas height on vertical overflow")
    parser.add_argument("--aspect", choices=list(ASPECT_PRESETS.keys()), default=None, help="Optional aspect ratio preset")
    parser.add_argument("--chrome-args", default=None, help="Comma-separated Chromium launch args override")
    parser.add_argument("--jpg", action="store_true", help="Also export compressed share JPG (<stem>_share.jpg) for chat groups")
    parser.add_argument("--jpg-quality", type=int, default=90, help="Share JPG quality (default: 90)")
    args = parser.parse_args()

    custom_args = [a.strip() for a in args.chrome_args.split(",") if a.strip()] if args.chrome_args else None
    res = render_poster(
        args.html,
        args.output,
        scale=args.scale,
        auto_long=args.auto_long,
        aspect=args.aspect,
        chrome_args=custom_args,
        export_jpg=args.jpg,
        jpg_quality=args.jpg_quality,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    sys.exit(0 if res["pass"] else 2)


if __name__ == "__main__":
    main()
