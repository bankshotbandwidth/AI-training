"""Exercise the actual CLI in an extracted, offline, path-independent workspace."""

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image


def ensure(condition, msg):
    if not condition:
        raise RuntimeError(msg)


def smoke(home):
    with tempfile.TemporaryDirectory() as d:
        working = Path(d).resolve()

        def call(op, **data):
            p = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(home / "scripts/poster.py"),
                    op,
                    "--work",
                    str(working),
                    "--stdin",
                ],
                input=json.dumps(data).encode(),
                capture_output=True,
                timeout=65,
                cwd=working,
            )
            r = json.loads(p.stdout)
            ensure(p.returncode == 0 and r.get("ok", True), str((op, r.get("issue"))))
            return r

        health = call("doctor")
        ensure(health["stage"] == "ready" and health["version"] == "6.1.0-rc.1", "doctor")
        ensure(not list(working.iterdir()), "probe files left behind")
        faces = call("fonts")["faces"]
        ensure(len(faces) == 9, "type catalog")
        q = {"context": "职工社团 园区风光", "top_k": 3}
        result = call("search", **q)
        uid = result["candidates"][0]["id"]
        trial = call("audition", query=q, slot=[0, 0, 800, 310], named=True)
        ensure(
            trial["candidates"][0]["id"] == uid
            and "zone" in trial["candidates"][0]["试放"]["居中铺满"],
            "audition",
        )
        placement = dict(slot=[0, 0, 800, 310], position=[0.5, 0.5], fit="cover", lines=[])
        check = call("inspect", query=q, ids=[uid], placement=placement)
        ensure(len(check["measurements"]) == 1, "inspect")
        manifest = dict(
            id="smoke",
            revision=1,
            mode="demo",
            preserve_order=True,
            canvas=dict(width=800, height=1040, scale=2),
            facts=[
                dict(id="title", text="兴趣社团开放周"),
                dict(id="time", text="周日 14:00"),
                dict(id="hint", text="扫码登记", group="info"),
            ],
            slots=dict(code=dict(asset="test", kind="qr", group="info", caption="hint")),
            assets=dict(test={"payload": "DEMO / APPLICATION"}),
        )
        (working / "job.json").write_text(json.dumps(manifest))
        ensure("data-fact" in call("inventory")["body"], "inventory")
        style = "#canvas{background:white;color:#142338;font:36px/1.45 sans-serif;padding:360px 54px 42px}#title{font-size:58px;font-weight:700}#time{margin:26px 0 46px;color:#c6c6c6}#code{display:block;width:196px;height:196px}"
        style += "#canvas{font-family:StudioSans,sans-serif}#title{font-family:StudioHarmony,StudioSans,sans-serif;font-weight:700}"
        reading = [dict(fields=["time", "code"], intent="确认时段与登记方式")]
        orig = call(
            "start",
            reading=reading,
            art=uid,
            binding=dict(id=uid, placement=placement, query=q),
            css=style,
        )
        ensure(orig["phase"] == "review" and orig["selected"] == 1, "first proof")

        def fake_receipt():
            # Local plumbing test only. No network or provider is involved.
            ticket = call("review", task="活动宣传")
            observed = call(
                "observe", attempt=ticket["attempt"], proof=ticket["proof"], observation="离线测试回执"
            )
            ensure(
                observed["evidence"]["阅读核对"]["阅读组_目标_各项_纵向占比"][0][0]
                == reading[0]["intent"],
                "bound reading intent",
            )
            local = observed["evidence"]["意图核对"]["局部可读性"]
            ensure(
                local["实测笔画"] and local["手机等效字号_按360宽"]["time"] == [16.2], "phone readback"
            )
            ensure(len(local["图框及四边外侧最近墨迹_间距字段行号"]) == 2, "media readback")
            return observed

        fake_receipt()
        rev = call(
            "revise", reason="检查时间反差", changes=[dict(id="time", style={"color": "#156450"})]
        )
        ensure(rev["phase"] == "verify" and rev["diff"]["pixels"]["outside"] == 0, "scope")
        fake_receipt()
        final = call("adopt")
        ensure(final["selected"] == 2 and final["closed"] and final["count"] == 2, "selection")
        for candidate in [orig, final]:
            p = Path(candidate["files"]["poster_final.png"])
            ensure(hashlib.sha256(p.read_bytes()).hexdigest() == candidate["selected_sha256"], "sha")
            with Image.open(p) as f:
                ensure(f.size == (1600, 2080), "size")
            audit = json.loads((p.parent / "report.json").read_bytes())
            ensure(
                set(audit["typography"]["loaded"]) == {"StudioHarmony", "StudioSans"}
                and all(f["state"] == "matched" for f in audit["typography"]["fields"]),
                "font receipt",
            )
            ensure([it["decoded"] for it in audit["qr"]] == [1, 1], "qr")
        ensure(call("status")["selected_sha256"] == final["selected_sha256"], "wrong output")
        print(
            "offline smoke ✓ doctor / audition / catalog / layout / QR / two immutable PNGs / selection",
            flush=True,
        )


if __name__ == "__main__":
    smoke(Path(sys.argv[1]).resolve())
