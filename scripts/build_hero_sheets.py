#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pre-generate lightweight numbered 2x5 visual hero contact sheets (heroes_sheet.jpg)
for all 8 enterprise scenarios so end-users can visually browse and pick hero #01~#10
in 0 seconds without ever touching file paths.
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
CUR = ROOT / "assets" / "curated_heroes"

SCENARIO_NAMES = {
    "01_external_recruitment": "01 外部招聘（社招 / 校招）",
    "02_internal_recruitment": "02 内部招聘（内部活水）",
    "03_event_agenda": "03 活动议程（峰会 / 论坛）",
    "04_invitation": "04 商务邀请函（品鉴 / 晚宴）",
    "05_training_promo": "05 培训宣传（训练营 / 认证）",
    "06_product_launch": "06 产品上线（系统发布 / 大屏）",
    "07_security_compliance": "07 安全合规（红线 / 宣贯）",
    "08_event_recruitment": "08 活动招募（赛事 / 社团）",
}


def _load_font(size: int):
    for fp in (
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        "/System/Library/Fonts/PingFang.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    ):
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def build_all_sheets():
    f_title = _load_font(30)
    f_sub = _load_font(18)
    f_badge = _load_font(22)

    cols, rows = 5, 3
    cw, ch = 260, 220
    pad, gap, hdr = 24, 14, 86
    W = pad * 2 + cols * cw + (cols - 1) * gap
    H = hdr + rows * ch + (rows - 1) * gap + pad

    total_kb = 0.0
    for sc_id, sc_title in SCENARIO_NAMES.items():
        sc_dir = CUR / sc_id
        if not sc_dir.exists():
            continue
        canvas = Image.new("RGB", (W, H), (245, 246, 249))
        draw = ImageDraw.Draw(canvas)
        draw.text((pad, 18), f"{sc_title} · 15 款离线精选底图速览", fill=(17, 19, 21), font=f_title)
        draw.text((pad, 56), "直接回复编号 1~15 即可秒换底图（例：『换成 11 号底图』或『用 13 号底图配方案 2』）", fill=(82, 92, 108), font=f_sub)

        for idx in range(1, 16):
            img_path = sc_dir / f"hero_{idx:02d}.jpg"
            r, c = divmod(idx - 1, cols)
            x = pad + c * (cw + gap)
            y = hdr + r * (ch + gap)
            if img_path.exists():
                im = Image.open(img_path).convert("RGB")
                # Center-crop to square thumbnail for clean uniform grid
                side = min(im.width, im.height)
                left = (im.width - side) // 2
                top = (im.height - side) // 2
                im = im.crop((left, top, left + side, top + side)).resize((cw, ch), Image.Resampling.LANCZOS)
                canvas.paste(im, (x, y))
            # Crisp numbered badge on top-left corner
            bx1, by1, bx2, by2 = x + 10, y + 10, x + 64, y + 46
            draw.rounded_rectangle([bx1, by1, bx2, by2], radius=8, fill=(214, 31, 44))
            draw.text((bx1 + 12, by1 + 5), f"#{idx:02d}", fill=(255, 255, 255), font=f_badge)

        out = sc_dir / "heroes_sheet.jpg"
        canvas.save(out, quality=84, optimize=True)
        kb = out.stat().st_size / 1024.0
        total_kb += kb
        print(f"[OK] {sc_id}/heroes_sheet.jpg ({kb:.1f} KB)")

    print(f"\nGenerated 8 scenario hero sheets (total {total_kb/1024:.2f} MB).")


if __name__ == "__main__":
    build_all_sheets()
