"""Compile a limited static markup dialect to a document served only from a memory route."""

import re

import html5lib
import tinycss2 as css

from .binding import bind_document
from .common import ASSET, ident, require

CSP = (
    "default-src 'none'; script-src 'none'; img-src 'self'; font-src 'self'; "
    "style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; "
    "frame-ancestors 'none'; connect-src 'none'; worker-src 'none'; object-src 'none'"
)
SVG = "{http://www.w3.org/2000/svg}"
TAGS = set(
    (
        "html head meta title style body main article header footer section div h1 h2 h3 h4 h5 h6 "
        "ol ul li dl dt dd p span b strong em i br wbr img figure figcaption blockquote "
        "aside small address time pre code abbr mark sub sup u s hr table caption "
        "thead tbody tfoot tr th td colgroup col ruby rt rp"
    ).split()
)
SVG_TAGS = set(
    "svg g path rect circle line ellipse polygon polyline defs linearGradient radialGradient "
    "stop clipPath mask text tspan".split()
)
GLOBAL = set(
    "id class style lang dir role aria-label aria-hidden data-canvas data-fact data-group data-slot".split()
)
SVG_ATTR = set(
    (
        "width height d viewBox fill stroke opacity fill-opacity stroke-opacity stroke-width "
        "stroke-linecap stroke-linejoin stroke-dasharray stroke-dashoffset x y rx ry x1 y1 "
        "x2 y2 cx cy r fx fy offset stop-color stop-opacity gradientUnits gradientTransform "
        "points transform preserveAspectRatio clip-path mask fill-rule clip-rule "
        "text-anchor font-size font-weight font-family dominant-baseline dx dy xmlns"
    ).split()
)
EXTRA = {
    "meta": {"name", "content", "charset"},
    "img": {"alt", "src", "width", "height"},
    "td": {"rowspan", "colspan"},
    "th": {"rowspan", "colspan"},
    "time": {"datetime"},
}
FUNCTIONS = set(
    (
        "linear-gradient radial-gradient conic-gradient repeating-linear-gradient "
        "repeating-radial-gradient repeating-conic-gradient rgb rgba hsl hsla hwb "
        "oklab oklch color color-mix calc min max clamp var translate translatex translatey "
        "translate3d translatez scale scalex scaley scale3d rotate rotatex rotatey rotatez "
        "skew skewx skewy matrix matrix3d perspective circle ellipse polygon inset path "
        "blur brightness contrast drop-shadow grayscale hue-rotate invert opacity saturate "
        "sepia minmax repeat fit-content counter counters nth-child nth-of-type "
        "nth-last-of-type nth-last-child not is where"
    ).split()
)
PROPS = re.compile(
    r"^(?:--[A-Za-z_][\w-]*|(?:-webkit-)?(?:"
    r"background|mask|display|align|justify|place|order|flex|grid|column|row|gap|position|inset|"
    r"overflow|border|box|width|height|top|bottom|left|right|size|margin|padding|float|clear|"
    r"max|min|inline|block|aspect-ratio|opacity|visibility|isolation|vertical-align|"
    r"transform|transform-origin|rotate|scale|translate|perspective|filter|backdrop-filter|"
    r"font|color|text|line|letter|word|white-space|tab-size|hyphens|writing-mode|direction|"
    r"mix-blend-mode|clip-path|z-index|content|counter|list-style|object|table|"
    r"fill|stroke|stop|paint-order|image-rendering|pointer-events"
    r")(?:-[a-z0-9]+)*)$"
)


def bind(value, resources):
    if re.fullmatch(r"#[A-Za-z][\w-]*", value):
        return value
    require(value.startswith("asset:"), "UNREGISTERED_URL")
    key = ident(value[6:])
    require(key in resources and resources[key].mime.startswith("image/"), "ASSET_UNKNOWN", key)
    return ASSET + key


def checked_tokens(tokens, resources, depth=0):
    require(depth <= 20, "CSS_DEPTH")
    out = []
    for t in tokens:
        if t.type == "url" or (t.type == "function" and t.lower_name == "url"):
            if t.type == "function":
                args = [v for v in t.arguments if v.type not in ("whitespace", "comment")]
                require(len(args) == 1 and args[0].type == "string", "BAD_URL")
                raw = args[0].value
            else:
                raw = t.value
            out.append('url("' + bind(raw, resources) + '")')
        elif t.type == "function":
            require(t.lower_name in FUNCTIONS, "CSS_FUNCTION")
            out.append(t.name + "(" + checked_tokens(t.arguments, resources, depth + 1) + ")")
        elif t.type in ("[] block", "() block"):
            out.append(t.type[0] + checked_tokens(t.content, resources, depth + 1) + t.type[1])
        else:
            require(t.type not in ("error", "bad-url", "at-keyword", "{} block"), "BAD_CSS")
            if t.type in ("number", "dimension", "percentage"):
                require(abs(t.value) <= 1_000_000, "CSS_LIMIT")
            out.append(t.serialize())
    return "".join(out)


def declarations(raw, resources):
    out = []
    for item in css.parse_declaration_list(raw, skip_comments=True, skip_whitespace=True):
        require(
            item.type == "declaration" and PROPS.fullmatch(item.lower_name),
            "CSS_PROPERTY",
            getattr(item, "lower_name", "")[:48],
        )
        val = checked_tokens(item.value, resources)
        if item.lower_name == "content":
            require(
                re.fullmatch(
                    r'\s*(?:""|none|normal|counter\(\s*[\w-]+(?:\s*,\s*decimal(?:-leading-zero)?)?\s*\))\s*',
                    val,
                ),
                "GENERATED_COPY",
            )
        require(
            item.lower_name not in ("text-transform", "-webkit-text-security") or val.strip() == "none",
            "TEXT_TRANSFORM",
        )
        out.append(item.name + ":" + val + ("!important" if item.important else ""))
    return ";".join(out)


def sanitize_css(raw, resources, inline=False, *, width=None):
    require(len(raw) <= 128000 and not any(c in raw for c in ("\\", "<", "\0")), "CSS_SYNTAX")
    if inline:
        return declarations(raw, resources)
    budget = 500

    def allow(rule):
        nonlocal budget
        budget -= 1
        require(budget >= 0, "CSS_LIMIT")
        require(rule.type == "qualified-rule", "CSS_AT_RULE")
        sel = checked_tokens(rule.prelude, resources)
        return sel + "{" + declarations(rule.content, resources) + "}"

    result = []
    for rule in css.parse_stylesheet(raw, skip_comments=True, skip_whitespace=True):
        if rule.type != "at-rule":
            result.append(allow(rule))
            continue
        # Only one literal viewport condition. Check *every* nested declaration, even
        # in a branch that cannot render. Never emit an at-rule into the browser.
        require(
            rule.lower_at_keyword == "media" and rule.content is not None and type(width) is int,
            "CSS_AT_RULE",
        )
        cond = css.serialize(rule.prelude).strip()
        match = re.fullmatch(
            r"(?i)(?:(?:screen|all)\s+and\s+)?\(\s*(min|max)-width\s*:\s*([0-9]{1,5})px\s*\)", cond
        )
        require(match is not None, "CSS_AT_RULE")
        threshold = int(match[2])
        checked = [
            allow(q)
            for q in css.parse_rule_list(rule.content, skip_whitespace=True, skip_comments=True)
        ]
        if width <= threshold if match[1].lower() == "max" else width >= threshold:
            result.extend(checked)
    return "".join(result)


def sanitize(source, resources, job=None, *, local_faces=None):
    parser = html5lib.HTMLParser(namespaceHTMLElements=False)
    doc = parser.parse(source)
    require(not parser.errors, "HTML_SYNTAX", detail=str(parser.errors[0][0]) if parser.errors else "")
    queue = [(doc, 0)]
    count = canvas_count = 0
    fonts = []
    if local_faces is not None:
        reserved = {k.casefold() for k in local_faces.faces}
        require(
            not any(
                k.casefold() in reserved and r.mime.startswith("font/") for k, r in resources.items()
            ),
            "RESERVED_FONT",
        )
        fonts.append(local_faces.declarations())
    for key, res in resources.items():
        if res.mime == "font/woff2":
            fonts.append(
                '@font-face{font-family:"' + key + '";src:url("' + ASSET + key + '") format("woff2")}'
            )
    while queue:
        node, depth = queue.pop()
        count += 1
        require(depth <= 42 and count <= 2200, "HTML_LIMIT")
        if not isinstance(node.tag, str):  # HTML comment
            require("<" not in (node.text or "") and ">" not in (node.text or ""), "HTML_COMMENT")
            continue
        queue.extend((c, depth + 1) for c in node)
        svg = node.tag.startswith(SVG)
        name = node.tag[len(SVG) :] if svg else node.tag
        require(name in (SVG_TAGS if svg else TAGS), "TAG_NOT_ALLOWED", name[:48])
        allowed = GLOBAL | (SVG_ATTR if svg else EXTRA.get(name, set()))
        for k, v in list(node.attrib.items()):
            if k == "{http://www.w3.org/2000/xmlns/}xmlns" and svg:
                require(v == SVG[1:-1], "BAD_NAMESPACE")
                del node.attrib[k]
                continue
            require(k in allowed and len(v) <= 50000, "ATTRIBUTE_NOT_ALLOWED", k[:48])
            if k == "style":
                node.set(k, sanitize_css(v, resources, True))
            elif k == "src":
                require(v.startswith("asset:"), "UNREGISTERED_URL")
                node.set(k, bind(v, resources))
            elif svg and k in SVG_ATTR:
                require(
                    "\\" not in v and "/*" not in v and not re.search(r"(?i)url\s*\((?!#[\w-]+\))", v),
                    "BAD_SVG",
                )
            elif k == "data-canvas":
                canvas_count += 1
            elif k in ("data-fact", "data-group", "data-slot"):
                ident(v)
        if name == "meta":
            require(
                node.get("charset", "utf-8").lower() == "utf-8"
                and node.get("name", "viewport") == "viewport",
                "BAD_META",
            )
        if name == "style":
            node.text = sanitize_css(
                node.text or "", resources, width=job["canvas"]["width"] if job else None
            )
        if name == "img":
            require("data-slot" in node.attrib and (job or "src" in node.attrib), "UNBOUND_IMAGE")
    require(canvas_count == 1, "CANVAS_COUNT")
    if job is not None:
        bind_document(doc, job)
    if fonts:
        from xml.etree.ElementTree import SubElement

        SubElement(doc.find("head"), "style").text = "".join(fonts)
    html = html5lib.serialize(
        doc, omit_optional_tags=False, quote_attr_values="always", escape_lt_in_attrs=True
    )
    return ("<!doctype html>" + html).encode()
