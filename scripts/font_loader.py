#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Local Offline Commercial-Free Display Font Registry & @font-face CSS Injector.
Scans assets/fonts/ for dropped-in .woff2/.ttf/.otf display fonts (SmileySans, SourceHanSerif,
AlibabaPuHuiTi, DINCondensed, etc.) and injects inline @font-face declarations automatically,
with zero external network requests and safe local OS fallbacks.
"""
from pathlib import Path

FONTS_DIR = Path(__file__).resolve().parents[1] / "assets" / "fonts"

FONT_SLOTS = [
    ("BYDDisplayKinetic", ["SmileySans*.woff2", "SmileySans*.ttf", "YouSheBiaoTiHei*.woff2", "YouSheBiaoTiHei*.ttf"]),
    ("BYDEditorialSerif", ["NotoSerifSC*.ttf", "SourceHanSerif*.woff2", "SourceHanSerif*.otf", "Huiwen*.woff2", "Huiwen*.ttf"]),
    ("BYDEnterpriseSans", ["NotoSansSC*.ttf", "AlibabaPuHuiTi*.woff2", "HarmonyOS_Sans*.woff2", "SourceHanSans*.woff2", "AlibabaPuHuiTi*.ttf"]),
    ("BYDNumericDIN", ["BarlowCondensed*.ttf", "BarlowCondensed*.woff2", "DIN*.woff2", "DIN*.ttf"]),
]


def _fmt_for_ext(ext: str) -> str:
    return {".woff2": "woff2", ".woff": "woff", ".ttf": "truetype", ".otf": "opentype"}.get(ext.lower(), "truetype")


def get_local_font_css() -> str:
    """Returns @font-face rules for any installed local fonts + unified CSS font-family variables."""
    rules = []
    loaded_families = {}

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
                    loaded_families[family] = str(fp.name)
                    break

    vars_css = (
        ":root {\n"
        "  --font-display: 'BYDDisplayKinetic', 'Bahnschrift', 'Microsoft YaHei UI', 'Microsoft YaHei', sans-serif;\n"
        "  --font-sans: 'BYDEnterpriseSans', 'Bahnschrift', 'Noto Sans', 'Microsoft YaHei UI', 'Microsoft YaHei', 'DengXian', sans-serif;\n"
        "  --font-serif: 'BYDEditorialSerif', 'Noto Serif', 'Georgia', 'SimSun', serif;\n"
        "  --font-numeric: 'BYDNumericDIN', 'Bahnschrift', 'Impact', sans-serif;\n"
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
