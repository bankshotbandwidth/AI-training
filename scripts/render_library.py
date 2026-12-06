#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Fast Batch Renderer + DOM Pre-Checker for the entire 16-template BYD Poster Library.
Reuses a single headless local Chrome/Edge browser instance for blazing speed.
"""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright
from render_and_inspect import DOM_INSPECTOR_JS, find_local_browser, scan_external_urls

LIB_ROOT = Path(r"d:\04_个人\海报制作skill\template_library")


def render_all(scale: int = 2):
    html_files = sorted(LIB_ROOT.glob("*/*/template.html"))
    browser_exe = find_local_browser()
    results = []

    with sync_playwright() as p:
        launch_kwargs = {"headless": True}
        if browser_exe:
            launch_kwargs["executable_path"] = browser_exe
        browser = p.chromium.launch(**launch_kwargs)
        context = browser.new_context(
            viewport={"width": 1080, "height": 1920},
            device_scale_factor=scale,
        )
        page = context.new_page()
        page.route("http://**/*", lambda route: route.abort())
        page.route("https://**/*", lambda route: route.abort())

        for hf in html_files:
            rel = hf.relative_to(LIB_ROOT).as_posix()
            out_png = hf.parent / "preview.png"
            ext_urls = scan_external_urls(hf)

            page.goto(hf.resolve().as_uri(), wait_until="load")
            page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
            page.wait_for_timeout(120)

            rep = page.evaluate(DOM_INSPECTOR_JS)
            rep["template"] = rel
            rep["externalUrlsBlocked"] = ext_urls

            canvas = page.locator(".poster-canvas").first
            if canvas.count() > 0:
                canvas.screenshot(path=str(out_png), type="png")
            else:
                page.screenshot(path=str(out_png), full_page=True, type="png")

            status = "PASS" if rep["issueCount"] == 0 and not ext_urls else "WARN"
            print(f"[{status}] {rel} | {rep['canvasWidth']}x{rep['canvasHeight']} | issues={rep['issueCount']}")
            if rep["issueCount"] > 0:
                print("   ->", json.dumps(rep["issues"], ensure_ascii=False))
            results.append(rep)

        browser.close()

    print(f"\nRendered {len(results)} templates total.")
    return results


if __name__ == "__main__":
    render_all(2)
