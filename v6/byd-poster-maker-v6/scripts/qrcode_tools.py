"""QR payloads stay local. Never follow a link or print authenticated payloads."""

import io

import qrcode
import zxingcpp
from PIL import Image

from .common import Reject, require


def make_qr(payload):
    require(isinstance(payload, str) and 0 < len(payload.encode()) <= 1500, "QR_INPUT")
    code = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=12, border=4)
    code.add_data(payload.encode("utf-8"), optimize=0)
    code.make(fit=True)
    buf = io.BytesIO()
    code.make_image().convert("RGB").save(buf, format="PNG")
    return buf.getvalue()


def decoded(im):
    return [
        obj.bytes
        for obj in zxingcpp.read_barcodes(im.convert("L"), formats=zxingcpp.BarcodeFormat.QRCode)
        if obj.valid
    ]


def check_input(im, payload, key):
    require(decoded(im) == [payload.encode("utf-8")], "QR_SOURCE_MISMATCH", key)


def verify_output(blob, regions, width, name):
    """Decode each final QR in its own rectangle, then catch unexpected codes globally."""
    with Image.open(io.BytesIO(blob)) as im:
        factor = im.width / width
        expected = []
        for item, bounds, payload in regions:
            x, y, w, h = bounds
            box = (
                max(0, round(x * factor) - 3),
                max(0, round(y * factor) - 3),
                min(im.width, round((x + w) * factor) + 3),
                min(im.height, round((y + h) * factor) + 3),
            )
            if box[2] <= box[0] or box[3] <= box[1]:
                raise Reject("QR_NOT_VISIBLE", item, name)
            goal = payload.encode("utf-8")
            require(decoded(im.crop(box)) == [goal], "QR_OUTPUT_MISMATCH", item, name)
            expected.append(goal)
        found = decoded(im)
        require(sorted(found) == sorted(expected), "QR_COUNT_OR_PAYLOAD", name)
        return {"format": name, "pixels": [im.width, im.height], "decoded": len(found)}
