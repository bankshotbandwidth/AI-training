"""Offline half of the host's text2img-drawer integration. No cloud credentials."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import stat
import sys

from PIL.Image import DecompressionBombError
from color_extractor import checked_raster

MODEL = "wan2.6-t2i"
SIZES = {"3:4":"1152*1536", "1:1":"1280*1280", "9:16":"1008*1792",
         "16:9":"1792*1008", "2.35:1":"2068*880"}
GENERATED = re.compile(r"ai_hero_[0-9a-f]{20}_[1-4]\.png")
LIBRARY = re.compile(r"sc0[1-8]_(?:0[1-9]|1[0-5])\.(?:jpg|png|webp)")


def checked_bytes(file, limit):
    meta = file.lstat()
    if not stat.S_ISREG(meta.st_mode) or meta.st_nlink != 1 or meta.st_size > limit:
        raise ValueError("INVALID_SESSION_FILE")
    with file.open("rb") as src:
        if not os.path.samestat(meta, os.fstat(src.fileno())):
            raise ValueError("FILE_CHANGED")
        data = src.read(limit+1)
    if len(data) != meta.st_size:
        raise ValueError("FILE_CHANGED")
    return data


def read_json(file):
    obj = json.loads(checked_bytes(file, 1024*1024))
    if not isinstance(obj, dict):
        raise ValueError("INVALID_RECORD")
    return obj


def plan(brief, subject, *, extend=True, seed=None):
    from scene_catalog import wan_prompt, draw_aspect
    if not isinstance(subject, str) or not 1 <= len(subject.strip()) <= 200 or re.search(
            r"[<>@\\\r\n]|://|\d{7,}|\bsk-",subject,re.I):
        raise ValueError("ONLY_PUBLIC_SUBJECT")
    aspect = draw_aspect(brief)
    if aspect not in SIZES:
        raise ValueError("INVALID_ASPECT")
    prompt = wan_prompt(dict(brief), subject.strip())
    if not isinstance(prompt,str) or not 1 <= len(prompt.strip()) <= 2100:
        raise ValueError("INVALID_PROMPT")
    if re.search(r"@|://|\bsk-|\d{7,}",prompt,re.I):
        raise ValueError("REVIEW_PROMPT")
    args = dict(prompt=prompt, n=1, watermark=False, prompt_extend=extend,
                negative_prompt="文字，数字，标识，二维码，水印", size=SIZES[aspect])
    if seed is not None:
        if type(seed) is not int or not 0 <= seed <= 2147483647:
            raise ValueError("INVALID_SEED")
        args["seed"] = seed
    return args


def inspect(folder, item):
    name = item.get("name")
    if not isinstance(name,str) or not GENERATED.fullmatch(name):
        raise ValueError("BAD_GENERATED_NAME")
    file = folder/name
    raw = checked_bytes(file, 32*1024*1024)
    if item.get("sha256") != hashlib.sha256(raw).hexdigest():
        raise ValueError("HERO_CHANGED")
    with checked_raster(file, expected="PNG",root=folder) as im:
        if im.width*im.height > 4096**2 or im.is_animated:
            raise ValueError("BAD_PNG")
        if im.size != (item.get("width"), item.get("height")):
            raise ValueError("SIZE_MISMATCH")
        im.load()
    return {k:item[k] for k in ("name","sha256","width","height")}


def valid_hero(folder, name):
    if not isinstance(name,str):
        return False
    if not GENERATED.fullmatch(name):
        return False
    try:
        record = read_json(Path(folder)/(name+".wan.json"))
        return (record.get("model")==MODEL and record.get("name")==name
                and inspect(Path(folder), record)["name"]==name)
    except (OSError, ValueError, TypeError, KeyError, SyntaxError, DecompressionBombError):
        return False


def register(folder, receipt, *, bind=False):
    if not (receipt.get("ok") is True and receipt.get("model")==MODEL
            and receipt.get("dry_run") is False and receipt.get("image_count")==1
            and isinstance(receipt.get("images"),list) and len(receipt["images"])==1
            and isinstance(receipt["images"][0],dict)):
        raise ValueError("REQUIRE_SINGLE_RESULT")
    from scene_catalog import pick
    config = read_json(folder/"brief.json")
    if config.get("mode")!="dynamic":raise ValueError("DYNAMIC_ONLY")
    selected = pick(config)
    design = selected["id"]
    palette = config.get("palette","original")
    item = inspect(folder,receipt["images"][0])
    name = item["name"]
    if (folder/(name+".prize.json")).exists():raise ValueError("REUSED_IMAGE")
    if receipt.get("hero") != name:
        raise ValueError("HERO_MISMATCH")
    record = folder/(name+".wan.json")
    if record.exists():
        previous=read_json(record)
        if (not valid_hero(folder,name) or previous.get("template")!=design or
                previous.get("edition")!=selected.get("edition") or previous.get("palette")!=palette):
            raise ValueError("RECORD_CONFLICT")
    else:
        data = dict(item,model=MODEL,template=design,palette=palette)
        if selected.get("edition"):data["edition"]=selected["edition"]
        rid = receipt.get("request_id")
        if isinstance(rid,str) and re.fullmatch("[a-zA-Z0-9_-]{1,100}",rid):
            data["request_id"]=rid
        with record.open("x",encoding="utf-8") as output:
            json.dump(data,output,ensure_ascii=False)
    if bind:
        brief_file = folder/"brief.json"
        brief = read_json(brief_file)
        brief["hero"]=name
        temp = folder/("wan-brief-"+secrets.token_hex(8)+".tmp")
        with temp.open("x",encoding="utf-8") as stream:
            json.dump(brief, stream, ensure_ascii=False,indent=2)
        temp.replace(brief_file)
    return {"ok":True,"hero":name,"model":MODEL,"bound":bind,**item}


def main():
    parser=argparse.ArgumentParser()
    commands=parser.add_subparsers(dest="action",required=True)
    p=commands.add_parser("plan")
    p.add_argument("session",type=Path)
    p.add_argument("--subject",required=True)
    p.add_argument("--seed",type=int)
    p.add_argument("--no-extend",action="store_true")
    r=commands.add_parser("register")
    r.add_argument("session",type=Path)
    r.add_argument("--bind",action="store_true")
    args=parser.parse_args()
    try:
        folder=args.session.resolve(strict=True)
        if args.action=="plan":
            result={"tool":"text2img-drawer","arguments":plan(read_json(folder/"brief.json"),
                    args.subject, extend=not args.no_extend,seed=args.seed)}
        else:
            result=register(folder,read_json(folder/"wan_result.json"),bind=args.bind)
        print(json.dumps(result,ensure_ascii=False))
    except (ValueError,OSError,KeyError,TypeError,SyntaxError,DecompressionBombError) as exc:
        code=str(exc) if re.fullmatch("[A-Z_]+",str(exc)) else "INVALID_WAN_INPUT"
        print(json.dumps(dict(ok=False,code=code)))
        sys.exit(2)


if __name__ == "__main__":
    main()
