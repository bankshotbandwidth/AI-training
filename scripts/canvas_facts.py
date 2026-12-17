"""Session-local source facts for free-form posters. Never infer requirements from a draft."""
import binascii
from collections import Counter
import hashlib
import json
import re
from urllib.parse import unquote_to_bytes, urlsplit

_WIDTH = str.maketrans({i: i - 65248 for i in range(0xFF01, 0xFF5F)})
_DATE = r"(?:(?:\d{4}年)?\d{1,2}月\d{1,2}日)"
_TIME = r"(?:[01]?\d|2[0-3]):[0-5]\d"
_RANGE = rf"{_TIME}(?:\s*[-–—~至]\s*{_TIME})?"
_NUMBER = r"[+\-−]?(?:[¥￥]\s*)?\d+(?:,\d{3})*(?:\.\d+)?\s*(?:%|亿元|万元|元|公里|千米|公斤|分钟|小时|km|kg|GB|MB)"
_TOKENS = re.compile(rf"(?<!\d)(?:{_DATE}|{_RANGE}(?!\d)|{_NUMBER})", re.I)
# Only extract strongly structured rows, not arbitrary prose after a time.
_ROW = re.compile(rf"(?:^|[;、\n]|议程:|流程:|场次:)\s*({_DATE})?\s*({_RANGE})"
                  r"[ \t]+([^;、。\n,!?]{1,50})(?=[;、。\n]|$)")
_WEEKDAY = re.compile(r"(?:周|星期|礼拜)[一二三四五六日天]")
_ATTRIBUTION = re.compile(r"数据(?:来源|来自|源自|取自|以.{1,20}为准)|统计口径[:：]")
_MAIL_RULE = re.compile(r"(?:邮件|邮箱|简历)(?:标题|主题|命名|文件名)|(?:投递|发送|应聘)(?:时)?(?:请|须|需|务必)?(?:备注|标明|写明|注明)")
_TEAM_HIRING = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]{2,}(?<!我们)(?<!我们的)团队[·|/]*(?:招聘|招募|诚聘|扩招|社招|校招)")
_JOB_RULE = re.compile(r"岗位职责|工作职责|主要职责|任职要求|任职资格|应聘条件|岗位要求|岗位描述|工作内容")
_SESSION_CHOICE = re.compile(r"任选其一|二选一|(?:任选|仅选|限选|只选|只能参加|限报|限参加)(?:其中)?[一1]场")
_CAPACITY_RULE = re.compile(r"(?:名额|席位|座位)(?:数量)?有限|额满(?:为止|即止|截止)|限报\d+人|仅限前\d+(?:人|名)")
_PRIZE_RULE = re.compile(r"(?:材料包|物料包|礼品包|礼包)领取|领取(?:材料包|物料包|礼品包|礼包)|(?:现场|当场|凭票|扫码|签到|到场)(?:即可|可|直接)?(?:领奖|兑奖|领[取到]?(?:奖品|礼品))|先到先得|送完即止")
_SUPPLY = re.compile(r"(?:材料|工具|物料)(?:包|费)?(?:由主办方|均|全部|可)?(?:现场|免费|统一|自行|需)?(?:提供|领取|发放|自备|自带)|(?:现场|免费|统一)(?:提供|发放)(?:全部|所有)?(?:材料|物料|工具)")
_JOB_LIST = re.compile(r"(?:急招|诚聘|招聘[: ]|岗位:)\s*([^,。;:\n]{2,120}?)\s*(\d{1,2})\s*个(?:岗位|职位)")
_KPI_PAIR = re.compile(r"(?:^|[。;、,:，\n])\s*([\u4e00-\u9fffA-Za-z][\u4e00-\u9fffA-Za-z0-9]{0,23})"
                       r"[ \t:]+([+\-−]?\d+(?:\.\d+)?%)")
_ID = re.compile(r"[A-Za-z0-9_-]{1,48}")


def compact(text):
    text = re.sub(r"\s+", "", text.translate(_WIDTH))
    return re.sub(r"(\d:\d{2})[–—~至](?=\d{1,2}:)", r"\1-", text)


def _pattern(value):
    # Do not let 5% match -5%, 15%, or 0.5%. A range is one fact.
    value = compact(value)
    prefix = r"(?<![\d.+\-−¥￥])" if value[0].isdigit() else ""
    suffix = r"(?![\d.%])" if value[-1].isdigit() else ""
    return re.compile(prefix + re.escape(value) + suffix)


def _tokens(text):
    return [compact(m[0]) for m in _TOKENS.finditer(text.translate(_WIDTH))]


def source_urls(prompt):
    """Match the same literal link for QR validation and the host's allowlist."""
    links = re.findall(r"https?://[a-zA-Z0-9_.~:/?&=%+#@!$*+-]+",prompt)
    return list(dict.fromkeys(links))


def from_prompt(prompt, previous=None, attachments=()):
    """Conservative automatic subset. For long documents use an approved selection."""
    facts = json.loads(json.dumps(previous)) if previous else {}
    groups = facts.setdefault("required_groups", [])
    assets = facts.setdefault("required_assets", [])
    required = facts.setdefault("required_text", [])
    text = prompt.translate(_WIDTH)
    urls = source_urls(prompt)
    if re.search(r"(删除|去掉|不要|不放|取消|无需|不需要|不用).{0,4}二维码|无二维码",text):
        facts.pop("required_qr",None)
    elif len(urls)==1 and "二维码" in text:
        # Keep only a fingerprint of the expected QR modules, never the URL in reports.
        if __package__:
            from .make_qrcode import generate_qr_svg
        else:
            from make_qrcode import generate_qr_svg
        svg = generate_qr_svg(urls[0])
        facts["required_qr"] = _digest(re.search(r'<path d="([^"]+)"',svg)[1].encode())
    # 9:16 can be a wall-clock reading. Remove only a stated aspect from
    # token extraction, retaining independently stated times, even identical ones.
    aspects = set()
    def aspect_token(m):
        value = m[0]
        if value=="9:16":
            left,right=text[:m.start()].rstrip(),text[m.end():].lstrip()
            if (re.search(r"(?:时间|上午|下午|早上|早晨|日|点|开场|开始|签到|集合|出发|截止|于|至|[-–—~])[: ]*$",left)
                    or re.match(r"(?:签到|集合|开场|入场|出发|开始|截止|至|[-–—~])",right)):
                return value
        aspects.add(value)
        return " "
    content_text = re.sub(r"(?<![\d.:])(?:9:16|16:9|3:4|1:1|2\.35:1)(?![\d:])",aspect_token,text)
    if len(aspects)>1:
        raise ValueError("CONFLICTING_ASPECT")
    if aspects:
        facts.update(aspect=aspects.pop(), allow_long=False)
    elif re.search(r"允许长图|可用长图|做成长图|可以加长",text):
        facts["allow_long"]=True
    for name in attachments:
        pos = text.find(name)
        if pos < 0:
            continue
        clause = re.split(r"[。;\n]", text[:pos])[-1]
        suffix = re.split(r"[,。;\n]", text[pos+len(name):])[0]
        if re.search(r"仅供参考|参考图|参考海报|仿作|无需展示|不用显示", clause + suffix):
            continue
        # A list of products can precede the instruction to show all the photos.
        display_set = (re.search(r"材料包|物料|产品图|实物图", clause)
                       and re.search(r"(?:同时|全部|均需|都要)展示[^。;]{0,32}(?:实拍|物料|产品图|实物图)", text))
        if display_set or re.search(r"讲师|主讲|照片|奖品|实拍|二维码|必须展示|必须使用|请使用", clause):
            if name not in assets:
                assets.append(name)
    if len(text) > 800:
        return facts

    for role,code in re.findall(r"(标题色?|正文色?|文字色?|背景色?|底色|强调色|点缀色)\s*(?:用|为|改为|使用|采用|指定|:)?\s*(#[A-Fa-f0-9]{6})(?![A-Fa-f0-9])",text):
        key = {"标题":"title","正文":"body","文字":"ink","背景":"bg","底色":"bg"}.get(role[:2],"accent")
        facts.setdefault("color_locks",{})[key] = code.upper()
    new = _tokens(content_text)
    if ("急招" in text and re.search("招聘|岗位|职位",text)
            and not re.search("不写|不要|取消|不再|去掉|改成|删除|只写|仅写",text)):
        new.append("急招")
    if "9:16" in aspects and "9:16" not in content_text:
        facts["exclude_aspect_label"] = True
    elif "9:16" in content_text:
        facts.pop("exclude_aspect_label",None)
    if not previous and re.search(r"全部信息|完整保留|不能丢|主办方[:：]", text):
        org = re.search(r"(?:^|[。;,]|主办方:)\s*([一-龥A-Za-z]{2,24}(?:工会|协会|学会|学院|中心|研究院|委员会))(?=举办|主办|承办|[。;,]|$)", text)
        if org and not re.search("不写|不署名|不展示主办",text):
            new.append(org[1])
            facts["organizer"] = org[1]
        for pattern in (r"参与对象:\s*([^,。;]{2,24})", r"(无需提前预约|无需预约)",
                        r"(?:^|[,。;])面向([^,。;]{2,18})(?=[,。;]|$)",
                        r"(?:^|[,。;])(免费参加|免费入场)(?=[,。;]|$)"):
            part = re.search(pattern,text)
            if part:
                new.append(part[1])
    # Capture only explicit local captions and purposes, never infer from a filename.
    for name in assets:
        if name not in text:
            continue
        prefix,suffix = text.split(name,1)
        before = re.split(r"[,。;\n]",prefix)[-1]
        caption = re.match(r"\s+([一-龥A-Za-z]{2,16})(?=[、,)。;])",suffix)
        named = re.search(r"(?:内含|包含|和|、|及)([一-龥A-Za-z]{2,14})\($",before)
        purpose = re.search(r"((?:活动)?通知微信群|微信群|通知群|报名|签到|咨询)(?:使用|请用|用)?(?:原码|二维码)(?:截图)?\s*\(?$",before)
        label = None
        if purpose:
            label = purpose[1]
        elif re.search(r"奖品|材料包|实物|产品图|物料",prefix[-120:]):
            label = caption[1] if caption else named[1] if named else None
        if label:
            links = facts.setdefault("asset_labels",{})
            links[name] = dict(id=f"a{assets.index(name)+1}",label=label,kind="qr" if purpose else "item")

    # Apply an allowlist only to an explicit, quoted, closed list of poster copy.
    literal = re.search(r"(?:^|[,。;])\s*(?:只写|仅写|只保留)\s*((?:「[^「」\n]{1,48}」\s*、?\s*){2,})(?=[,。;]|$)", text)
    if literal and not previous:
        facts["only_text"] = re.findall(r"「([^「」]+)」", literal[1])
    elif previous and re.search("改成|改为|修改|调整为|补充|添加|增加|删除|去掉|换成", text):
        facts.pop("only_text", None)
    if re.search(r"名额|限报|限额|额满|席位|座位|仅限前|限[0-9]+人",compact(text)):
        facts.pop("no_added_capacity",None)
    elif not previous and re.search("报名|参加|预约|入场",text):
        facts["no_added_capacity"] = True
    if re.search("领奖|兑奖|领取|先到先得|送完即止",text):
        facts.pop("no_added_prize_rule",None)
    elif not previous and re.search("奖品|礼品|材料包|物料包|礼包",text):
        facts["no_added_prize_rule"] = True
    # Lock only explicitly counted and delimited job lists. Never infer duties from a role.
    for count,items in re.findall(r"(\d{1,2})个(?:岗位|职位):\s*([^,。;:\n]{2,120})",text):
        roles = [v.strip() for v in items.split("、")]
        if len(roles)==int(count) and all(re.fullmatch(r"[\w +#/()-]{2,32}",v) for v in roles):
            new.extend(roles)
    for items, count in _JOB_LIST.findall(text):
        roles = [v.strip() for v in items.split("、")]
        if len(roles) == int(count) and all(re.fullmatch(r"[\w +#/()-]{2,32}", v) for v in roles):
            new.extend(roles)
    for flag, pattern in (("no_added_mail_rule", _MAIL_RULE), ("no_added_job_rule", _JOB_RULE),
                          ("no_added_team", re.compile("团队"))):
        if pattern.search(compact(text)):
            facts.pop(flag, None)
        elif not previous and re.search(r"招聘|社招|校招|急招|诚聘", text) and re.search(r"投递|简历|应聘", text):
            facts[flag] = True
    if _WEEKDAY.search(compact(text)):
        facts.pop("no_added_weekday", None)
    elif re.search(_DATE, text) and not previous:
        facts["no_added_weekday"] = True
    if _ATTRIBUTION.search(compact(text)) or "口径" in text:
        facts.pop("no_added_attribution", None)
    elif not previous and any(v.endswith("%") for v in new):
        facts["no_added_attribution"] = True

    # Lists of activities with no associated quantities are copy, not a distribution.
    # Leave quantified or ambiguous briefs alone, including subsequent data updates.
    if re.search(r"人数|占比|统计|图表|各占|比例|分别为|[0-9]+(?:人|次|票|%)", compact(text)):
        facts.pop("text_only_labels", None)
    elif not previous:
        for names in re.findall(r"(?:玩法|活动项目|体验项目|课程模块):\s*([^。;,\n]{3,100})", text):
            labels = [compact(name) for name in names.split("、")]
            if 2 <= len(labels) <= 10 and all(re.fullmatch(r"[一-鿿A-Za-z]{2,16}", v) for v in labels):
                facts.setdefault("text_only_labels", []).extend(labels)
                new.extend(labels)

    # A reporting period is a business fact, even in a small decorative footer.
    if re.search(r"20\d{2}年|\d{1,2}月|本月|当月|今日|当前日期|今年|上月",text):
        facts.pop("no_added_period",None)
    elif not previous and re.search("月报|季报|年报|看板|图表|进度环",text):
        facts["no_added_period"]=True
    # Names describe contents, never terms of supply. Keep event types
    # explicitly attached to a quoted title in a call for participants.
    if re.search(r"提供|发放|自带|自备|领取|自理|供应",text):
        facts.pop("no_added_supply",None)
    elif not previous and re.search(r"材料(?:包含|包|有|包括)|物料(?:包|有|包括)|工具清单",text):
        facts["no_added_supply"]=True
    if not previous and not facts.get("only_text") and not re.search("不写|省略|不要显示|无需写",text):
        new.extend(re.findall(r"」\s*([一-龥]{0,8}(?:工作坊|分享会|训练营|研讨会|体验课))(?=招募|报名|招生)",text))
        for label in re.findall(r"(?:^|[。;,])\s*([一-龥]{1,6}(?:分享会|研讨会|训练营))(?=「)",text):
            if not re.search("请|制作|做|举办|参加|一场|关于|需要|设计一",label):
                new.append(label)
    # Freeze explicit count series only in a requested bar chart. A number
    # elsewhere (or a correct axis title) cannot justify a wrong unit on a bar.
    if not previous:
        for clause in re.split(r"[。;\n]",text):
            if not re.search("条形图|柱状图",clause) or re.search("不要|不用|取消|转换|换算",clause):
                continue
            counts = re.findall(r"(?:^|[、,:])\s*([一-龥A-Za-z][一-龥A-Za-z0-9]{0,16})\s+"
                                r"(\d+(?:\.\d+)?)\s*(条|人|件|次|票|个|台|份|辆|万元|元)(?=[、, ]|$)",clause)
            if len(counts)>=2 and len({u for _,_,u in counts})==1 and len({k for k,_,_ in counts})==len(counts):
                facts["bar_values"]={k:v+u for k,v,u in counts}
    elif facts.get("bar_values") and re.search(r"改为|修改|改成|删除|去掉|换算", text):
        for label in facts["bar_values"]:
            if label in text:
                replacement = re.search(re.escape(label)+r"\s*(?:改为|改成|修改为)\s*(\d+(?:\.\d+)?)\s*(条|人|件|次|票|个|台|份|辆|万元|元)",text)
                if not replacement:
                    raise ValueError("FACT_CONFLICT")
                facts["bar_values"][label]=replacement[1]+replacement[2]
    # Only bind an explicit progress-ring request with a fully parseable list.
    # Ambiguous prose and mixed charts still use the usual source checks.
    if not previous and "进度环" in text and not re.search("不要.*进度环|不用.*进度环|不使用.*进度环", text):
        # "下半部进度环显示处理率 83.5%" contains a layout instruction
        # followed by the first label. Keep decimal strings byte-for-byte.
        pairs = [(re.sub(r"^.*?进度环(?:显示|展示|呈现|标注|列出|表示|分别为|为)\s*(?=.)","",k),v)
                 for k,v in _KPI_PAIR.findall(text)]
        if (len(pairs) >= 2 and len(dict(pairs)) == len(pairs)
                and [v for _,v in pairs] == [v for v in new if v.endswith("%")]
                and all(re.fullmatch(r"\d+(?:\.\d+)?%", v) and float(v[:-1]) <= 100 for _,v in pairs)):
            facts["progress_values"] = dict(pairs)
            if not re.search(r"[a-zA-Z]|英文|双语|英语|外语", text):
                facts["no_english_kicker"] = True
    if previous and re.search(r"[a-zA-Z]|英文|双语|英语|外语",text):
        facts.pop("no_english_kicker",None)
    # Short event notices often list a bare venue directly after date and time.
    if not previous and not facts.get("only_text"):
        for venue in re.findall(rf"{_DATE}\s*{_RANGE}\s*,\s*(?:地点[: ]*)?"
                                r"([一-龥a-zA-Z0-9]{1,16}(?:工坊|展厅|会场|礼堂|会议室|报告厅|剧场|广场|体育馆|球场))(?=[,。;\n]|$)", text):
            if not re.search(r"改到|更换|请|不要|无需|取消|参观|进入|原定|报名|待定|另行|不在",venue):
                new.append(venue)
    # A short speaker credit can share parentheses with the photo filename.
    # Do not turn crop instructions, optional credits or filenames into required copy.
    if not previous and not facts.get("only_text") and not re.search(
            r"(?:不要|不写|忽略|省略|隐藏|不放|无需|只写|不展示|不用).{0,8}(?:职务|头衔|职称|身份|职业|姓名|职位)", text):
        for name, role in re.findall(
                r"(?:主讲(?:嘉宾|人)?|讲师|分享人|演讲者)\s*:?\s*([一-龥·]{2,8})\s*\("
                r"\s*((?:[一-龥a-zA-Z0-9· ]{1,22}师|[一-龥a-zA-Z0-9· ]{0,22}(?:编辑|教授|研究员|顾问|经理|总监|负责人|主任|博士|专家)))\s*[,)]", text):
            if not re.search("不要|不写|无需|可选|隐藏|省略|不展示", role):
                new.extend([name,role])
    # Named titles, explicit contact addresses and verbatim numbered lists.
    new.extend(re.findall(r"「([^「」\n]{1,48})」", text))
    new.extend(re.findall(r"[a-zA-Z0-9._+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", text))
    if re.search("必须全部|完整展示|不能截断", text):
        new.extend(re.findall(r"(?:^|[ :\n])\d+\.\s+([^。;\n]{1,50}?)(?=\s+\d+\.\s+|[。;\n]|$)", text))

    if previous and re.search(r"改成|改为|修改为|调整为|换成|改到", text):
        # Replace only an unambiguous date or time. Do not silently rewrite another row.
        for kind in (_DATE, _RANGE, _NUMBER):
            before = [x for x in required if re.fullmatch(kind, x, re.I)]
            grouped = [(g, i) for g in groups for i, x in enumerate(g["keep"]) if re.fullmatch(kind, x, re.I)]
            after = [x for x in new if re.fullmatch(kind, x, re.I)]
            if not after or not (before or grouped):
                continue
            previous_values = before + [compact(g["keep"][i]) for g, i in grouped]
            if after[-1] in previous_values:
                continue
            targets = [x for x in previous_values if x in after[:-1]] or previous_values
            if len(targets) != 1 or len(set(after) - set(previous_values)) != 1:
                raise ValueError("FACT_CONFLICT")
            old = targets[0]
            for label, value in facts.get("progress_values", {}).items():
                if value == old:
                    facts["progress_values"][label] = after[-1]
            if old in before:
                required.remove(old)
            else:
                for group, index in grouped:
                    if compact(group["keep"][index]) == old:
                        group["keep"][index] = after[-1]
            forbidden = facts.setdefault("superseded", [])
            if after[-1] in forbidden:
                forbidden.remove(after[-1])
            forbidden.append(old)
            new = [x for x in new if x != old]

    for match in _ROW.finditer(content_text):
        day, time, label = match.groups()
        if not day and not re.search(r"议程:|流程:", text[:match.start()+4]):
            continue
        keep = [v.strip() for v in (day, time, label) if v and v.strip()]
        groups.append({"id": f"s{len(groups)+1}", "keep": keep, "exact": not day})
    # Two time slots do not imply an attendance limit or a choice requirement.
    if re.search("任选|二选一|限选|限报|只选|仅选|限参加|只能参加|最多参加", compact(text)):
        facts.pop("no_added_session_choice", None)
    elif not previous and len([g for g in groups if not g.get("exact")]) >= 2:
        facts["no_added_session_choice"] = True
    for value in new:
        if value not in required and not any(value == compact(k) for g in groups for k in g["keep"]):
            required.append(value)
    return facts


ASPECT_PRESETS = {
    "9:16": (1080, 1920),
    "3:4": (1080, 1440),
    "16:9": (1920, 1080),
    "1:1": (1080, 1080),
    "2.35:1": (1800, 766),
}


def validate(facts):
    if not isinstance(facts, dict):
        raise ValueError("INVALID_FACTS")
    if "required_qr" in facts and not re.fullmatch(r"[a-f0-9]{64}",str(facts["required_qr"])):
        raise ValueError("INVALID_QR_DIGEST")
    if "aspect" in facts and facts["aspect"] not in ASPECT_PRESETS:
        raise ValueError("INVALID_ASPECT")
    bars = facts.get("bar_values", {})
    if not isinstance(bars,dict) or any(not isinstance(k,str) or not compact(k) or
            not isinstance(v,str) or not re.fullmatch(r"\d+(?:\.\d+)?(?:条|人|件|次|票|个|台|份|辆|万元|元)",v)
            for k,v in bars.items()):
        raise ValueError("INVALID_BAR_VALUES")
    progress = facts.get("progress_values", {})
    if not isinstance(progress, dict) or any(
        not isinstance(k, str) or not compact(k) or not isinstance(v, str) or not compact(v)
        for k, v in progress.items()
    ):
        raise ValueError("INVALID_PROGRESS_VALUES")
    for flag in ("no_added_supply", "no_added_period", "no_english_kicker", "allow_long", "no_added_weekday", "no_added_attribution", "no_added_mail_rule", "no_added_job_rule", "no_added_prize_rule", "no_added_team", "no_added_capacity", "no_added_session_choice"):
        if flag in facts and type(facts[flag]) is not bool:
            raise ValueError("INVALID_FACTS")
    charts = facts.get("required_charts", {})
    if not isinstance(charts, dict) or any(
        not isinstance(k, str) or not _ID.fullmatch(k) or type(v) is not int or v < 1
        for k,v in charts.items()
    ):
        raise ValueError("INVALID_FACT_CHART")
    derivatives = facts.get("approved_derivatives", {})
    if not isinstance(derivatives, dict) or not all(
        isinstance(values, list) and all(isinstance(v, str) for v in values)
        for values in derivatives.values()
    ):
        raise ValueError("INVALID_FACT_ASSET")
    for name in ("required_assets", "required_text", "superseded", "text_only_labels", "only_text"):
        values = facts.get(name, [])
        if not isinstance(values, list) or not all(isinstance(v, str) and compact(v) for v in values):
            raise ValueError("INVALID_FACTS")
    locks = facts.get("color_locks",{})
    if not isinstance(locks,dict) or any(k not in ("title","body","ink","bg","accent")
        or not isinstance(v,str) or not re.fullmatch("#[A-Fa-f0-9]{6}",v) for k,v in locks.items()):
        raise ValueError("INVALID_COLOR_LOCK")
    links = facts.get("asset_labels",{})
    if not isinstance(links,dict) or any(
        name not in facts.get("required_assets",[]) or not isinstance(v,dict)
        or not isinstance(v.get("label"),str) or not compact(v["label"])
        or v.get("kind") not in ("item","qr") or not isinstance(v.get("id"),str) or not _ID.fullmatch(v["id"])
        for name,v in links.items()):
        raise ValueError("INVALID_ASSET_LABEL")
    groups = facts.get("required_groups", [])
    if not isinstance(groups, list):
        raise ValueError("INVALID_FACTS")
    seen = set()
    for group in groups:
        if not isinstance(group, dict):
            raise ValueError("INVALID_FACT_GROUP")
        key, keep = group.get("id"), group.get("keep")
        if (not isinstance(key, str) or not _ID.fullmatch(key) or key in seen or
                not isinstance(keep, list) or not keep or not all(isinstance(s, str) and compact(s) for s in keep)
                or not isinstance(group.get("exact", False), bool)):
            raise ValueError("INVALID_FACT_GROUP")
        seen.add(key)
    return facts


def read_facts(path):
    raw = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() == ".json":
        return validate(json.loads(raw))
    attachments = re.findall(r"(?<![\w./])(?:fixtures/)?[\w.-]+\.(?:png|jpe?g|webp|gif)\b", raw, re.I)
    return validate(from_prompt(raw, attachments=attachments))


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def bind_assets(facts, folder, derivatives=None):
    """Resolve only named local files under the session root, never URLs from the page."""
    root = folder.resolve()
    bindings = []
    for name in facts.get("required_assets", []):
        file = (root / name).resolve()
        if not file.is_relative_to(root) or file.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
            raise ValueError("INVALID_FACT_ASSET")
        refs = set()
        if file.is_file():
            digest = _digest(file.read_bytes())
            # macOS temporary sessions may be addressed via /var or /private/var.
            refs.update((_image_ref(file.as_uri()), _image_ref((folder / name).absolute().as_uri()), digest))
            refs.update(_image_ref(v) for v in (derivatives or {}).get(digest, []))
        bindings.append(refs)
    return bindings


def _image_ref(url):
    if url.startswith("file:"):
        # Chromium may leave parentheses unescaped while Path.as_uri encodes them.
        parts = urlsplit(url)
        return ("file", parts.netloc, unquote_to_bytes(parts.path))
    if not url.startswith("data:image/"):
        return url
    header, _, body = url.partition(",")
    try:
        data = binascii.a2b_base64(body) if ";base64" in header else unquote_to_bytes(body)
        return _digest(data)
    except (ValueError, binascii.Error):
        return None


# Return only visible text fragments, group boundaries and actual loaded image sources.
# A shared heading must opt in to a fixed set of row IDs. DOM ancestors are never
# considered additional evidence for a fragment already used by another row.
_VISIBLE = r"""
(checkColors) => {
  const root = document.querySelector('.poster-canvas') || document.body;
  function covered(el, x, y) {
    for (const above of document.elementsFromPoint(x,y)) {
      if (above === el || el.contains(above)) return false;
      const s=getComputedStyle(above);
      if (+s.opacity<.98 || above.contains(el)) continue;
      if (above.tagName==='IMG' || s.backgroundColor.startsWith('rgb(')) return true;
    }
    return false;
  }
  function visible(el, rect, image=false) {
    let x=rect.left, y=rect.top, r=rect.right, b=rect.bottom, opacity=1;
    for (let n=el; n; n=n.parentElement) {
      const s=getComputedStyle(n), bounds=n.getBoundingClientRect();
      opacity *= Number(s.opacity);
      if (opacity < .05 || s.display==='none' || s.visibility!=='visible' ||
          s.contentVisibility==='hidden' || /opacity\(0\)/.test(s.filter)) return false;
      if (n===root || s.overflowX!=='visible') {x=Math.max(x,bounds.left);r=Math.min(r,bounds.right);}
      if (n===root || s.overflowY!=='visible') {y=Math.max(y,bounds.top);b=Math.min(b,bounds.bottom);}
      if (n===root) break;
    }
    if (image) {
      if (Math.min(r-x,b-y)<16 || (r-x)*(b-y)<Math.max(1024,rect.width*rect.height*.1)) return false;
    } else if (r-x<1 || b-y<2 || r-x<rect.width-2 || b-y<rect.height-2) return false;
    // Check interior samples for opaque overlays. Off-viewport rows are still
    // visible in a full long-poster screenshot.
    if (y>=innerHeight || x>=innerWidth) return true;
    return [.25,.5,.75].some(f=>!covered(el,x+(r-x)*f,y+(b-y)*.5));
  }
  const positions=[], imageBoxes=[];
  const painted={title:new Set(),body:new Set(),ink:new Set(),bg:new Set(),accent:new Set()};
  function addColor(role,color){
    if(!color.startsWith('rgb('))return;
    const rgb=color.slice(4,-1).split(',').map(Number);
    painted[role].add('#'+rgb.map(c=>c.toString(16).padStart(2,'0')).join('').toUpperCase());
  }
  addColor('bg',getComputedStyle(root).backgroundColor);
  if(checkColors)for(const el of root.querySelectorAll('*')){
    const r=el.getBoundingClientRect();
    if(r.width<1||r.height<1||!visible(el,r))continue;
    const s=getComputedStyle(el);
    addColor('accent',s.backgroundColor);
    for(const edge of ['Top','Right','Bottom','Left'])
      if(parseFloat(s['border'+edge+'Width']))addColor('accent',s['border'+edge+'Color']);
    if(el.ownerSVGElement){addColor('accent',s.fill);addColor('accent',s.stroke);}
  }
  const box=(el,r)=>[r.left,r.top,r.right,r.bottom,el.closest('[data-asset-group]')?.dataset.assetGroup||null];
  const blocks=new Map(), rows=[], shared=[], fragments=[], images=[], runs=new Map();
  const chartItems = new Map(), charts = [], headings = new Map();
  const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);
  let node;
  while ((node=walker.nextNode())) {
    const el=node.parentElement, text=node.nodeValue.trim();
    if (!text || el.closest('script,style,template,noscript')) continue;
    const s=getComputedStyle(el);
    const ink=el.ownerSVGElement ? s.fill : s.webkitTextFillColor || s.color;
    if (parseFloat(s.fontSize)<2 || ink==='none' || /rgba\(.*?, 0\)$/.test(ink)) continue;
    const range=document.createRange(); range.selectNodeContents(node);
    const rects=[...range.getClientRects()].filter(r=>r.width>0 && r.height>0);
    if (!rects.length || !rects.every(r=>visible(el,r))) continue;
    if(checkColors&&!el.ownerSVGElement){
      addColor(el.closest("h1,.h1,.hero-title,.main-title")?"title":"body",ink);
      addColor("ink",ink);addColor("accent",ink);
    }
    const mark = el.closest('svg [data-item-id]');
    if (mark) {
      if (!chartItems.has(mark)) chartItems.set(mark,[]);
      chartItems.get(mark).push(text);
    }
    let block=el;
    while (block!==root && getComputedStyle(block).display==='inline') block=block.parentElement;
    if (!runs.has(block)) runs.set(block, []);
    const id=fragments.push(text)-1;
    runs.get(block).push(id);
    positions.push(box(el,range.getBoundingClientRect()));
    // A heading may intentionally break across block-level spans or small tags.
    const heading = el.closest("h1,h2,h3,h4");
    if (heading && root.contains(heading)) {
      if (!headings.has(heading)) headings.set(heading, []);
      headings.get(heading).push(id);
    }
    const header=el.closest('[data-fact-shared]');
    if (header) {shared.push({id,keys:header.dataset.factShared.split(/\s+/)});continue;}
    for(let n=el; n && n!==root; n=n.parentElement) {
      const key=n.getAttribute('data-fact-group');
      if (key!==null || !getComputedStyle(n).display.startsWith('inline') || n===el) {
        if (!blocks.has(n)) blocks.set(n,{ids:[],key});
        blocks.get(n).ids.push(id);
      }
      if (key!==null) break;
    }
  }
  for (const [el,row] of blocks) {
    const owner=el.closest('[data-fact-group]');
    if (!owner || owner===el) rows.push(row);
  }
  for (const img of root.querySelectorAll('img')) {
    if (img.complete && img.naturalWidth && img.naturalHeight && visible(img,img.getBoundingClientRect(),true)){
      images.push(img.currentSrc);
      imageBoxes.push(box(img,img.getBoundingClientRect()));
    }
  }
  for (const slot of root.querySelectorAll('[data-chart]')) {
    const svg=slot.querySelector(':scope > svg');
    if (!svg || !visible(svg,svg.getBoundingClientRect(),true)) continue;
    const marks=[...svg.querySelectorAll('[data-item-id]')];
    const tiny = root.getBoundingClientRect().width >= 1000 && marks.some(mark =>
      [...mark.querySelectorAll('text,tspan')].some(el => {
        const m=el.getScreenCTM();
        return m && parseFloat(getComputedStyle(el).fontSize)*Math.hypot(m.c,m.d)<13;
      }));
    charts.push([slot.getAttribute('data-chart'), marks.filter(m=>chartItems.has(m)).length, tiny]);
  }
  const progress = [...chartItems].filter(([mark]) => mark.querySelector('circle[stroke-width]'))
                                  .map(([,texts])=>texts);
  const qrPaths=[];
  for(const svg of root.querySelectorAll('svg[shape-rendering="crispEdges"]')) {
    const r=svg.getBoundingClientRect(), path=svg.querySelector("path");
    if(!path || Math.min(r.width,r.height)<96 || Math.abs(r.width-r.height)>2 ||
       r.left<root.getBoundingClientRect().left-1 || r.right>root.getBoundingClientRect().right+1 ||
       r.top<root.getBoundingClientRect().top-1 || r.bottom>root.getBoundingClientRect().bottom+1)continue;
    const s=getComputedStyle(path);
    if(s.fill!=="none" && +s.fillOpacity>.5 && visible(path,path.getBoundingClientRect(),true))
      qrPaths.push(path.getAttribute("d")||"");
  }
  const colors=Object.fromEntries(Object.entries(painted).map(([k,v])=>[k,[...v]]));
  return {colors,fragments,rows,shared,positions,imageBoxes,images,charts,progress,chartRows:[...chartItems.values()],qrPaths,headings:[...headings.values()],runs:[...runs.values()]};
}
"""


def _matches(text, group):
    remaining = text
    for token in sorted(group["keep"], key=lambda k: -len(compact(k))):
        remaining, count = _pattern(token).subn("\0", remaining, count=1)
        if not count:
            return False
    return not group.get("exact") or not remaining.strip("\0·|/•:、.。")


def check_facts(page, facts, bindings):
    groups = facts.get("required_groups", [])
    required = facts.get("required_text", [])
    superseded = facts.get("superseded", [])
    charts = facts.get("required_charts", {})
    total = len(groups) + len(required) + len(bindings) + len(superseded) + len(charts)
    progress = facts.get("progress_values", {})
    total += len(facts.get("color_locks",{})) + len(facts.get("asset_labels",{}))
    total += len(facts.get("bar_values",{}))+len(progress)+int(bool(facts.get("required_qr")))
    if not total and not facts.get("no_added_supply") and not facts.get("no_added_period") and not facts.get("exclude_aspect_label") and not facts.get("no_added_capacity") and not facts.get("text_only_labels") and not facts.get("only_text"):
        return {"status": "uncovered", "matched": 0, "required": 0}, []
    dom = page.evaluate(_VISIBLE,bool(facts.get("color_locks")))
    fragments = [compact(x) for x in dom["fragments"]]
    issues = []

    def fail(code, target):
        issues.append(dict(type=code, target=target, severity="ERROR", detail="Check against frozen source"))

    for role,code in facts.get("color_locks",{}).items():
        if code.upper() not in dom["colors"][role]:
            fail("EXPLICIT_COLOR_MISSING",role)
            issues[-1].update(required=code,detail="指定色未在对应角色实际使用。")
    # Reassemble inline text before comparing numbers. A separate span with a
    # minus sign is still part of the displayed value.
    runs = dom["runs"]
    texts = [compact("".join(fragments[i] for i in ids)) for ids in runs]
    if facts.get("no_added_period") and any(re.search(r"20\d{2}年(?:[01]?\d月|第?[一二三四1-4]季度)",v) for v in texts):
        fail("UNSOURCED_REPORT_PERIOD","period")
        issues[-1].update(detail="原文没有报告期间，删除自行补写的年月或季度。")
    if facts.get("no_english_kicker") and any(re.fullmatch(r"[A-Za-z]{3,32}",v) for v in texts):
        fail("UNSOURCED_ENGLISH_KICKER","no_english_kicker")
    for flag, pattern, code in (("no_added_session_choice", _SESSION_CHOICE, "UNSOURCED_SESSION_CHOICE"),
                                ("no_added_capacity", _CAPACITY_RULE, "UNSOURCED_CAPACITY"),
                                ("no_added_team", _TEAM_HIRING, "UNSOURCED_TEAM"),
                                ("no_added_supply", _SUPPLY, "UNSOURCED_MATERIAL_SUPPLY"),
                                ("no_added_prize_rule", _PRIZE_RULE, "UNSOURCED_PRIZE_RULE"),
                                ("no_added_mail_rule", _MAIL_RULE, "UNSOURCED_MAIL_RULE"),
                                ("no_added_job_rule", _JOB_RULE, "UNSOURCED_JOB_RULE"),
                                ("no_added_weekday", _WEEKDAY, "UNSOURCED_WEEKDAY"),
                                ("no_added_attribution", _ATTRIBUTION, "UNSOURCED_ATTRIBUTION")):
        if facts.get(flag) and any(pattern.search(value) for value in texts):
            fail(code, flag)
            if code=="UNSOURCED_MATERIAL_SUPPLY":
                issues[-1].update(detail="原文只给出材料名称，删除自行补写的提供、自备或发放方式。")
    if facts.get("required_qr") and facts["required_qr"] not in {_digest(d.encode()) for d in dom["qrPaths"]}:
        fail("QR_MISSING_OR_MISMATCH","[data-qr]")
    if facts.get("only_text"):
        # Ignore visual separators and order. Required strings still match individually below.
        def letters(values):
            return Counter(re.findall(r"[^\W_]", compact("".join(values))))
        if letters(fragments) - letters(facts["only_text"]):
            fail("UNSOURCED_EXTRA_COPY", "only_text")
    text_only = {compact(v) for v in facts.get("text_only_labels", [])}
    for i, row in enumerate(dom["chartRows"]):
        if text_only.intersection(compact(v) for v in row):
            fail("UNSOURCED_CHART_DATA", f"chartRow[{i}]")
    for i,(label,value) in enumerate(facts.get("bar_values",{}).items()):
        matching=[[compact(t) for t in row] for row in dom["chartRows"] if compact(label) in [compact(t) for t in row]]
        if len(matching)!=1 or compact(value) not in matching[0]:
            fail("BAR_VALUE_MISMATCH",f"bar[{i}]")
            issues[-1].update(required=label+" "+value, detail="图表每项按原文绑定标签、数值与单位。")
    rings = [[compact(t) for t in item] for item in dom["progress"]]
    for i, (label, value) in enumerate(progress.items()):
        if not any(compact(label) == "".join(item[1:]) and compact(value) == item[0] for item in rings):
            fail("PROGRESS_MISMATCH", f"progress[{i}]")
    # Never join numeric facts, addresses or separate headings. Strict group matching
    # below still uses the original block boundaries and only visible fragments.
    headings = []
    for ids in dom["headings"]:
        value = ""
        for index in ids:
            part = fragments[index]
            if value and part and (value[-1].isdigit() and part[0] in "0123456789.%:" or
                                   value[-1] in "+-.−:" and part[0].isdigit()):
                value += "\0"
            value += part
        headings.append(value)
    for i, token in enumerate(required):
        pattern = _pattern(token)
        phrase = compact(token)
        heading_match = (re.search(r"[A-Za-z\u4e00-\u9fff]", phrase)
                         and re.fullmatch(r"[A-Za-z0-9\u4e00-\u9fff·]+", phrase)
                         and any(pattern.search(h) for h in headings))
        if not heading_match and not any(pattern.search(value) for value in texts):
            fail("FACT_MISSING", f"text[{i}]")
    for i, token in enumerate(superseded):
        if any(token in _tokens(value) for value in texts):
            fail("FACT_SUPERSEDED", f"previous[{i}]")

    # A wrapper containing multiple rows cannot prove pairing. Restrict inferred
    # matches to the innermost card containing the group's distinguishing fields.
    rows = sorted(dom["rows"], key=lambda row: len(row["ids"]))
    run_by_id = {i: run for run in map(frozenset, runs) for i in run}
    consumed = set()
    for ordinal, group in enumerate(groups, 1):
        key = group["id"]
        shared = [h["id"] for h in dom["shared"] if key in h["keys"]]
        # A separately required event date/range can be marked as a shared header.
        # Don't append it to strict agenda rows or use it to satisfy a missing row time.
        if shared and group.get("exact"):
            header = "".join(fragments[i] for i in shared)
            header = re.sub(r"^(?:活动|会议)?时间:?", "", header)
            # Evaluation can require individual row times again in required_text.
            # Keep them mandatory on their rows, never in the global header.
            row_times = {compact(t) for g in groups for t in g["keep"] if re.fullmatch(_TIME, compact(t))}
            global_times = [compact(t) for t in required if compact(t) not in row_times
                            and re.fullmatch(_DATE+"|"+_RANGE, compact(t))]
            if header and global_times and _matches(header, {"keep":global_times, "exact":True}):
                shared = []
        for row in rows:
            ids = row["ids"]
            indices = set(ids)
            if row["key"] not in (None, key) or consumed.intersection(ids):
                continue
            if any(not run_by_id[i].issubset(indices) for i in ids):
                continue
            # A block ordinal and the next date are separate numbers. Keep inline
            # spans together so splitting a sign or a digit cannot change a value.
            parts = []
            prev = None
            for index in ids + (shared if row["key"] == key else []):
                token = fragments[index]
                if (prev is not None and run_by_id[prev] != run_by_id[index]
                        and fragments[prev][-1:].isdigit() and token[:1].isdigit()):
                    parts.append("\0")
                parts.append(token)
                prev = index
            value = "".join(parts)
            if row["key"] is None and any(
                other["id"] != key and any(compact(t) in value and t not in group["keep"] for t in other["keep"])
                for other in groups
            ):
                continue
            matched = _matches(value, group)
            # Strict agenda cards may start with an independent row number.
            # Never strip a prefix from the time itself or accept arbitrary extras.
            if (not matched and group.get("exact") and row["key"] == key and len(ids) >= 2
                    and len(run_by_id[ids[0]]) == 1
                    and fragments[ids[0]] in (str(ordinal), f"{ordinal:02d}")
                    and any(re.fullmatch(_RANGE, compact(k)) for k in group["keep"])):
                matched = _matches(value[len(fragments[ids[0]]):], group)
            if matched:
                consumed.update(ids)
                break
        else:
            fail("FACT_GROUP_MISMATCH", key)

    for key, count in charts.items():
        matches = [(n, tiny) for name, n, tiny in dom["charts"] if name == key]
        if len(matches) != 1 or matches[0][0] != count:
            fail("CHART_NOT_VISIBLE", key)
        elif matches[0][1]:
            fail("CHART_TEXT_TOO_SMALL", key)

    loaded = [_image_ref(src) for src in dom["images"]]
    boxes = list(dom["imageBoxes"])
    links = facts.get("asset_labels",{})
    paired = []
    if facts.get("exclude_aspect_label") and any(re.search(r"(?<!\d)9:16(?!\d)",s) for s in texts):
        fail("ASPECT_PRINTED","aspect")
        issues[-1].update(detail="画幅只设宽高，请删除误印的 9:16。")
    if facts.get("organizer") and "".join(fragments).count(compact(facts["organizer"]))>1:
        fail("ORGANIZER_REPEATED","organizer")
    for i, refs in enumerate(bindings):
        match = next((ref for ref in loaded if ref in refs), None)
        if match is None:
            fail("REQUIRED_ASSET_NOT_VISIBLE" if refs else "REQUIRED_ASSET_MISSING", f"asset[{i}]")
        else:
            box = boxes.pop(loaded.index(match))
            loaded.remove(match)
            name = facts["required_assets"][i]
            if name in links:
                paired.append((links[name],box))
    # Labels can be inline spans. Check distance to actual visible text, including
    # competing product photos, even if markup claims the right group.
    def distance(a,b):
        dx = max(0,a[0]-b[2],b[0]-a[2])
        dy = max(0,a[1]-b[3],b[1]-a[3])
        return (dx*dx+dy*dy)**.5 + .08*abs(a[0]+a[2]-b[0]-b[2])
    for link,box in paired:
        viable = []
        for ids,value in zip(runs,texts):
            rect = dom["positions"][ids[0]]
            if (box[4] or rect[4]) and (box[4]!=link["id"] or rect[4]!=box[4]):
                continue
            gap = distance(box,rect)
            if gap>max(100,min(180,(box[2]-box[0])*.5)):
                continue
            if any(distance(other,rect)+5<gap for _,other in paired):
                continue
            viable.append((gap,value))
        label = compact(link["label"])
        good = [gap for gap,value in viable if label in value]
        conflict = (link["kind"]=="qr" and "群" in label and
                    any(re.search("扫码报名|报名码|报名入口|扫码领取",v) or
                        ("报名" in v and d<=min(good,default=0)+6) for d,v in viable))
        if not good or conflict:
            fail("ASSET_LABEL_MISMATCH",link["id"])
            issues[-1].update(required=link["label"],detail="将原图与对应名称或用途紧贴同组，费用另列。")

    return {"status": "failed" if issues else ("passed" if total else "uncovered"), "matched": total-sum(not e["type"].startswith("UNSOURCED_") for e in issues),
            "required": total, "groups": len(groups), "assets": len(bindings)}, issues
