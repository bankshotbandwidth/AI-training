"""All file names and expected hashes come from the external job, never the draft."""

import io
import re
from dataclasses import dataclass

from PIL import Image, UnidentifiedImageError

from .common import Reject, digest, ident, read_regular, require
from .qrcode_tools import check_input, make_qr


@dataclass(frozen=True)
class Resource:
    name: str
    mime: str
    body: bytes
    width: int = 0
    height: int = 0
    payload: str = ""


def raster(data, key, payload=""):
    try:
        with Image.open(io.BytesIO(data), formats=["PNG", "JPEG", "WEBP"]) as im:
            require(
                im.width * im.height <= 16_000_000
                and max(im.size) <= 10000
                and not getattr(im, "is_animated", False),
                "IMAGE_LIMIT",
                key,
            )
            require(im.getexif().get(274, 1) == 1, "NORMALIZE_ORIENTATION", key)
            im.load()
            if payload:
                check_input(im, payload, key)
            return Resource(key, Image.MIME[im.format], data, im.width, im.height, payload)
    except (
        UnidentifiedImageError,
        OSError,
        SyntaxError,
        ValueError,
        Image.DecompressionBombError,
    ) as exc:
        raise Reject("INVALID_IMAGE", key) from exc


def load(folder, specs):
    require(isinstance(specs, dict) and len(specs) <= 48, "ASSET_LIMIT")
    loaded = {}
    pixels = 0
    total = 0
    for key, item in specs.items():
        ident(key)
        require(
            isinstance(item, dict) and set(item) <= {"file", "sha256", "payload", "font"},
            "BAD_ASSET",
            key,
        )
        payload = item.get("payload", "")
        require(
            isinstance(payload, str) and ("payload" not in item or 0 < len(payload.encode()) <= 4096),
            "QR_INPUT",
            key,
        )
        if "file" in item:
            filename = item["file"]
            require(
                isinstance(filename, str)
                and re.fullmatch(r"[\w-][\w .-]{0,150}", filename)
                and folder.is_dir()
                and not folder.is_symlink(),
                "BAD_ASSET_PATH",
                key,
            )
            try:
                data = read_regular(folder / filename, 16_000_000)
            except Reject as exc:
                raise Reject(exc.issue["code"], key) from exc
            require(digest(data) == item.get("sha256"), "ASSET_HASH", key)
        else:
            require(set(item) == {"payload"}, "BAD_ASSET", key)
            data = make_qr(payload)
        total += len(data)
        require(total < 72_000_000, "ASSET_LIMIT")
        if item.get("font") is True:
            require(data.startswith(b"wOF2") and not payload, "BAD_FONT", key)
            res = Resource(key, "font/woff2", data)
        else:
            res = raster(data, key, payload)
        pixels += res.width * res.height
        require(pixels <= 60_000_000, "IMAGE_LIMIT")
        loaded[key] = res
    return loaded
