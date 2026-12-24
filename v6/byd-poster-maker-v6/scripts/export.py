"""Encode both deliverables in memory and verify before writing into a private stage."""

import io

from PIL import Image

from .common import digest, require
from .qrcode_tools import verify_output


def export(stage, png, size, job, regions, report):
    with Image.open(io.BytesIO(png)) as source:
        require(source.size == size, "PIXEL_SIZE", detail=str(source.size))
        w, h = source.size
        if "ratio" in job["canvas"]:
            a, b = job["canvas"]["ratio"]
            require(abs(w * b - h * a) <= max(a, b) / 2, "OUTPUT_RATIO")
        im = source.convert("RGB")
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=93, subsampling=0)
    share = buf.getvalue()
    report["qr"] = [
        verify_output(blob, regions, job["canvas"]["width"], format_)
        for blob, format_ in [(png, "png"), (share, "jpg")]
    ]
    small = io.BytesIO()
    im.thumbnail((480, 3000), Image.Resampling.LANCZOS)
    im.save(small, "JPEG", quality=93, subsampling=0)
    files = {
        "poster_final.png": png,
        "poster_final_share.jpg": share,
        "poster_preview.jpg": small.getvalue(),
    }
    report.update(pngWidth=w, pngHeight=h, files={n: digest(data) for n, data in files.items()})
    for name, blob in files.items():
        require(len(blob) <= 192_000_000, "FILE_LIMIT")
        (stage / name).write_bytes(blob)
