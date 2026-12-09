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
from pathlib import Path
from playwright.sync_api import sync_playwright

BROWSER_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
    "/usr/bin/google-chrome",
    "/usr/bin/google-chrome-stable",
    "/usr/bin/microsoft-edge",
]

DOM_INSPECTOR_JS = """
() => {
  const issues = [];
  const canvas = document.querySelector('.poster-canvas') || document.body;
  const canvasRect = canvas.getBoundingClientRect();

  // 1. Broken images
  document.querySelectorAll('img').forEach((img, idx) => {
    if (!img.complete || img.naturalWidth === 0) {
      issues.push({
        type: 'BROKEN_IMAGE',
        severity: 'ERROR',
        target: img.getAttribute('src') || `img[${idx}]`,
        detail: 'Image failed to load or has zero naturalWidth'
      });
    }
  });

  // 2. Vertical canvas overflow on fixed-height canvas
  const csCanvas = window.getComputedStyle(canvas);
  const isFixed = canvas.classList.contains('fixed-9-16') || canvas.classList.contains('fixed-3-4') ||
                  (csCanvas.height !== 'auto' && !canvas.classList.contains('auto-long'));
  if (isFixed && canvas.scrollHeight > canvas.clientHeight + 4) {
    issues.push({
      type: 'CANVAS_VERTICAL_OVERFLOW',
      severity: 'ERROR',
      target: '.poster-canvas',
      detail: `scrollHeight (${canvas.scrollHeight}px) exceeds clientHeight (${canvas.clientHeight}px) by ${canvas.scrollHeight - canvas.clientHeight}px`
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

  // 8. Cross-block duplicate content check (catches repeated info items across cards/sections)
  const seenBlocks = new Map();
  const contentCandidates = Array.from(canvas.querySelectorAll('h1, h2, h3, h4, p, li, div, span')).filter((el) => {
    if (el.hasAttribute('data-slot')) return false;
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
    for p in BROWSER_CANDIDATES:
        if os.path.exists(p):
            return p
    return None


def scan_external_urls(html_path: Path) -> list[str]:
    content = html_path.read_text(encoding="utf-8")
    matches = re.findall(
        r'(?:src|href|url)\s*[\(=]\s*["\']?(https?://[^"\'\)\s>]+)',
        content,
        flags=re.I,
    )
    return [m for m in matches if "w3.org" not in m]


ASPECT_PRESETS = {
    "9:16": (1080, 1920),
    "3:4": (1080, 1440),
    "16:9": (1920, 1080),
    "1:1": (1080, 1080),
    "2.35:1": (1800, 766),
}


def render_poster(
    html_path: Path,
    out_png: Path,
    scale: float = 2,
    auto_long: bool = False,
    aspect: str | None = None,
) -> dict:
    ext_urls = scan_external_urls(html_path)
    browser_exe = find_local_browser()
    vp_w, vp_h = ASPECT_PRESETS.get(aspect, (1920, 1920))

    with sync_playwright() as p:
        launch_kwargs = {"headless": True}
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

        report["externalUrlsBlocked"] = ext_urls
        report["autoExpandedToLong"] = auto_expanded
        report["browserUsed"] = browser_exe or "playwright-bundled"
        if ext_urls:
            report["pass"] = False

        canvas = page.locator(".poster-canvas").first
        out_png.parent.mkdir(parents=True, exist_ok=True)
        if canvas.count() > 0:
            canvas.screenshot(path=str(out_png), type="png")
        else:
            page.screenshot(path=str(out_png), full_page=True, type="png")

        browser.close()
    return report


def main():
    parser = argparse.ArgumentParser(description="Offline Poster Renderer & 5D DOM Inspector")
    parser.add_argument("html", type=Path, help="Input self-contained HTML file")
    parser.add_argument("output", type=Path, help="Output PNG file path")
    parser.add_argument("--scale", type=float, default=2, help="Device scale factor (default: 2)")
    parser.add_argument("--auto-long", action="store_true", help="Auto-expand canvas height on vertical overflow")
    parser.add_argument("--aspect", choices=list(ASPECT_PRESETS.keys()), default=None, help="Optional aspect ratio preset")
    args = parser.parse_args()

    res = render_poster(args.html, args.output, scale=args.scale, auto_long=args.auto_long, aspect=args.aspect)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    sys.exit(0 if res["pass"] else 2)


if __name__ == "__main__":
    main()
