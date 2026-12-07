#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Local Offline Commercial-Free Display Font Registry & @font-face CSS Injector.
Scans assets/fonts/ for installed .woff2/.ttf/.otf commercial-free display fonts (9 families):
  1. BYDDisplayKinetic   -> SmileySans-Oblique.woff2          (得意黑 · 动感现代展示标题)
  2. BYDEditorialSerif   -> NotoSerifSC-Variable.woff2        (思源宋体 · 杂志/礼仪衬线)
  3. BYDEnterpriseSans   -> NotoSansSC-Variable.woff2         (思源黑体 · 企业现代正文/稳重标题)
  4. BYDNumericDIN       -> BarlowCondensed-Bold.ttf          (Barlow Condensed · 巨型数字/英文标)
  5. BYDWenKai           -> LXGWWenKai-Medium.woff2           (霞鹜文楷 · 温润人文书卷楷体)
  6. BYDBrushCalligraphy -> MaShanZheng-Regular.woff2         (马善政毛笔楷书 · 国潮书法标题)
  7. BYDImpactDisplay    -> YouSheBiaoTiHei.woff2             (优设标题黑 · 硬核赛事/发布冲击标题)
  8. BYDPlayfulRound     -> ZCOOLQingKeHuangYou-Regular.woff2 (站酷庆科黄油体 · 趣味派对圆体)
  9. BYDArtMincho        -> Huiwen-Mincho.woff2               (汇文明朝体 · 复古书刊美术馆文艺宋体)
Zero external network requests with safe local OS fallbacks.
"""
from pathlib import Path

FONTS_DIR = Path(__file__).resolve().parents[1] / "assets" / "fonts"

FONT_SLOTS = [
    ("BYDDisplayKinetic", ["SmileySans*.woff2", "SmileySans*.ttf"]),
    ("BYDEditorialSerif", ["NotoSerifSC*.woff2", "NotoSerifSC*.ttf", "SourceHanSerif*.woff2"]),
    ("BYDEnterpriseSans", ["NotoSansSC*.woff2", "NotoSansSC*.ttf", "AlibabaPuHuiTi*.woff2", "HarmonyOS_Sans*.woff2"]),
    ("BYDNumericDIN", ["BarlowCondensed*.woff2", "BarlowCondensed*.ttf", "DIN*.woff2", "DIN*.ttf"]),
    ("BYDWenKai", ["LXGWWenKai*.woff2", "LXGWWenKai*.ttf"]),
    ("BYDBrushCalligraphy", ["MaShanZheng*.woff2", "MaShanZheng*.ttf"]),
    ("BYDImpactDisplay", ["YouSheBiaoTiHei*.woff2", "YouSheBiaoTiHei*.ttf"]),
    ("BYDPlayfulRound", ["ZCOOLQingKeHuangYou*.woff2", "ZCOOLQingKeHuangYou*.ttf"]),
    ("BYDArtMincho", ["Huiwen*.woff2", "Huiwen*.ttf"]),
]


def _fmt_for_ext(ext: str) -> str:
    return {".woff2": "woff2", ".woff": "woff", ".ttf": "truetype", ".otf": "opentype"}.get(ext.lower(), "truetype")


def get_local_font_css() -> str:
    """Returns @font-face rules for any installed local fonts + unified CSS font-family variables."""
    rules = []

    if FONTS_DIR.exists():
        for family, patterns in FONT_SLOTS:
            for pat in patterns:
                matches = sorted(FONTS_DIR.glob(pat))
                if matches:
                    fp = matches[0].resolve()
                    fmt = _fmt_for_ext(fp.suffix)
                    rules.append(
                        f"@font-face {{\n"
                        f"  font-family: '{family}';\n"
                        f"  src: url('{fp.as_uri()}') format('{fmt}');\n"
                        f"  font-weight: 100 900;\n"
                        f"  font-display: block;\n"
                        f"}}"
                    )
                    break

    vars_css = (
        ":root {\n"
        "  --font-display: 'BYDDisplayKinetic', 'Bahnschrift', 'Microsoft YaHei UI', 'Microsoft YaHei', sans-serif;\n"
        "  --font-sans: 'BYDEnterpriseSans', 'Bahnschrift', 'Noto Sans', 'Microsoft YaHei UI', 'Microsoft YaHei', 'DengXian', sans-serif;\n"
        "  --font-serif: 'BYDEditorialSerif', 'Noto Serif', 'Georgia', 'SimSun', serif;\n"
        "  --font-numeric: 'BYDNumericDIN', 'Bahnschrift', 'Impact', sans-serif;\n"
        "  --font-kai: 'BYDWenKai', 'BYDEditorialSerif', 'KaiTi', 'STKaiti', serif;\n"
        "  --font-brush: 'BYDBrushCalligraphy', 'BYDWenKai', 'KaiTi', serif;\n"
        "  --font-impact: 'BYDImpactDisplay', 'BYDDisplayKinetic', 'Microsoft YaHei', sans-serif;\n"
        "  --font-playful: 'BYDPlayfulRound', 'BYDDisplayKinetic', 'Microsoft YaHei', sans-serif;\n"
        "  --font-art-serif: 'BYDArtMincho', 'BYDEditorialSerif', 'Songti SC', serif;\n"
        "  --font-mono: 'Consolas', 'Bahnschrift', monospace;\n"
        "}"
    )
    return "\n".join(rules + [vars_css])


def list_installed_fonts() -> dict:
    found = {}
    if FONTS_DIR.exists():
        for family, patterns in FONT_SLOTS:
            for pat in patterns:
                matches = sorted(FONTS_DIR.glob(pat))
                if matches:
                    found[family] = matches[0].name
                    break
    return found


if __name__ == "__main__":
    print("Installed local display fonts:", list_installed_fonts())
    print(get_local_font_css())
