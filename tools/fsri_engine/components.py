"""Shared web components (layer 5). Every dynamic value passes through esc() or safe_href()."""
import re

from .sanitize import esc, safe_href

EXTERNAL_MARK = '<span aria-hidden="true"> ↗</span>'


class Ctx:
    """Rendering context for one page in one language."""

    def __init__(self, lang, text, page_key, path, site, preview, build_info):
        self.lang, self.t, self.page_key, self.path, self.site = lang, text, page_key, path, site
        self.preview, self.build_info = preview, build_info
        depth = path.count("/")
        self.root = "../" * depth
        self.dir = path.rsplit("/", 1)[0] if "/" in path else ""

    def ui(self, key):
        return self.t["ui"][key]

    def href(self, target):
        """Link to a site-relative target (from the site root) or an allowlisted external URL."""
        if target.startswith(("https://", "mailto:", "#")):
            return safe_href(target)
        return safe_href(self.root + target, self.dir)

    def page_url(self, base, lang=None):
        lang = lang or self.lang
        suffix = self.site["languages"][lang]["suffix"]
        return f"{base}{suffix}.html"

    def bi(self, value):
        return value.get(self.lang) if isinstance(value, dict) else value


def preview_mark(ctx, decision):
    if decision is not None and decision.preview_only:
        return (f' <span class="preview-mark" title="{esc(ctx.ui("preview_mark_title"))}">'
                f'{esc(ctx.ui("preview_mark"))}</span>')
    return ""


def link(ctx, url, label, url_sv=None, cls=""):
    target = url_sv if (ctx.lang == "sv" and url_sv) else url
    ext = target.startswith("https://")
    extra = f' class="{esc(cls)}"' if cls else ""
    if ext:
        return (f'<a href="{ctx.href(target)}"{extra} rel="noopener">{esc(label)}{EXTERNAL_MARK}'
                f'<span class="visually-hidden"> ({esc(ctx.ui("external"))})</span></a>')
    return f'<a href="{ctx.href(target)}"{extra}>{esc(label)}</a>'


def badge(text, code):
    return f'<span class="badge m-{esc(code)}">{esc(text)}</span>'


def kind_badge(ctx, kind):
    return f'<span class="badge kind">{esc(ctx.t["kinds"].get(kind, kind))}</span>'


def maturity_badge(ctx, entry):
    label = entry.get("maturity_label")
    text = ctx.bi(label) if label else ctx.t["maturity"].get(entry.get("maturity_code", ""), "")
    return badge(text, entry.get("maturity_code", "UNLABELLED")) if text else ""


def header(ctx, alt_path):
    t = ctx.t
    items = []
    for key in ctx.site["nav"]:
        base = ctx.site["pages"][key]
        url = ctx.page_url(base)
        current = ' aria-current="page"' if key == ctx.page_key else ""
        items.append(f'<li><a href="{ctx.href(url)}"{current}>{esc(t["nav"][key])}</a></li>')
    inst = ctx.site["institute"]
    other = t["ui"]["other_language_code"]
    return (
        '<header class="site-header"><div class="container">'
        f'<a class="brand" href="{ctx.href(ctx.page_url("index"))}">'
        f'{wordmark("span")}'
        f'<span class="brand-tagline">{esc(inst["tagline"])}</span></a>'
        f'<button class="nav-toggle" type="button" aria-expanded="false" aria-controls="site-nav">{esc(t["ui"]["menu"])}</button>'
        f'<nav id="site-nav" class="site-nav" aria-label="{esc(t["ui"]["main_nav"])}"><ul>{"".join(items)}</ul></nav>'
        f'<p class="lang-switch"><a href="{ctx.href(alt_path)}" hreflang="{esc(other)}" lang="{esc(other)}">'
        f'{esc(t["ui"]["other_language"])}</a></p>'
        f'{theme_button(t["ui"])}'
        '</div></header>'
    )


def theme_button(ui):
    """Colour theme switch: Auto (device setting), Light, Dark. Hidden until fsri.js shows it, so a visitor
    without JavaScript never sees a button that does nothing; the page then follows the device setting."""
    return ('<button class="theme-toggle" type="button" hidden'
            f' data-label="{esc(ui["theme"])}" data-auto="{esc(ui["theme_auto"])}" data-light="{esc(ui["theme_light"])}"'
            f' data-dark="{esc(ui["theme_dark"])}" data-auto-hint="{esc(ui["theme_auto_hint"])}">'
            f'<span class="theme-icon" aria-hidden="true"></span><span class="theme-text">{esc(ui["theme_auto"])}</span></button>')


WORDMARK = ("Field", "Shift", " Research Institute")


def wordmark(tag, stacked=False):
    """The FSRI word logo: "FieldShift" as one word with only "Shift" in gold, then "Research Institute".

    Horizontal (one line) is first choice in headers. The stacked variant puts "RESEARCH INSTITUTE" in
    small spaced capitals on a second line, for narrow places such as the footer (and, through CSS,
    the header on small screens). Both read "FieldShift™ Research Institute" as text: the trademark sign
    sits discreetly raised after "FieldShift" (FSRI-B16). The full name "FieldShift Research Institute"
    stays in titles, metadata and running text.
    """
    a, b, c = WORDMARK
    cls = "brand-name wordmark wordmark--stacked" if stacked else "brand-name wordmark"
    return (f'<{tag} class="{cls}">{esc(a)}<span class="wordmark-shift">{esc(b)}</span>{TM_MARK}'
            f'<span class="wordmark-ri">{esc(c)}</span></{tag}>')


TM_MARK = '<sup class="tm">™</sup>'
_TOKEN = re.compile(r"(<!--.*?-->|<[^>]+>)", re.S)
_OPEN = re.compile(r"<\s*([a-zA-Z][\w-]*)([^>]*)>")
_CLOSE = re.compile(r"<\s*/\s*([a-zA-Z][\w-]*)\s*>")
_VOID = {"br", "img", "hr", "meta", "link", "input", "source", "wbr", "area", "base", "col", "embed", "track"}
_SKIP_TAGS = {"script", "style", "title", "head", "header", "nav", "footer", "svg", "code", "pre", "textarea"}
_SKIP_CLASS = re.compile(r"\b(wordmark|brand|logo|masthead|breadcrumb)", re.I)
_FIRST = re.compile(r"FieldShift(?!\w|\.org)")


def mark_first_mention(markup):
    """Add a raised ™ after the first "FieldShift" in running text (FSRI-B16).

    Only text between tags counts: never attributes, scripts, styles, headers, navigation, footers, logos or
    code. Returns (markup, changed). If the text already carries the sign at its first mention, nothing changes.
    """
    parts = _TOKEN.split(markup)
    stack = []
    for i, part in enumerate(parts):
        if not part:
            continue
        if part.startswith("<"):
            if part.startswith("<!--") or part.startswith("<!"):
                continue
            close = _CLOSE.match(part)
            if close:
                name = close.group(1).lower()
                for k in range(len(stack) - 1, -1, -1):
                    if stack[k][0] == name:
                        del stack[k:]
                        break
                continue
            m = _OPEN.match(part)
            if m:
                name, attrs = m.group(1).lower(), m.group(2)
                if name in _VOID or attrs.rstrip().endswith("/"):
                    continue
                cls = re.search(r'class\s*=\s*"([^"]*)"', attrs)
                skip = name in _SKIP_TAGS or bool(cls and _SKIP_CLASS.search(cls.group(1)))
                stack.append((name, skip))
            continue
        if any(skip for _, skip in stack):
            continue
        m = _FIRST.search(part)
        if not m:
            continue
        if part[m.end():m.end() + 1] == "™" or parts[i + 1:i + 2] == ['<sup class="tm">']:
            return markup, False  # already marked
        parts[i] = part[:m.end()] + TM_MARK + part[m.end():]
        return "".join(parts), True
    return markup, False


def footer(ctx):
    t, site = ctx.t, ctx.site
    inst = site["institute"]
    return (
        '<footer class="site-footer"><div class="container">'
        f'<div>{wordmark("p", stacked=True)}<p class="brand-tagline">{esc(inst["tagline"])}</p>'
        f'<p>{esc(t["ui"]["footer_note"])}</p></div>'
        f'<div><p><strong>{esc(t["ui"]["contact"])}</strong></p><p>{esc(site["contact"]["display"])}</p>'
        f'<p>{link(ctx, site["repository_url"], t["ui"]["repository"])}</p></div>'
        f'<div><p class="meta">{esc(t["ui"]["built"])}: {esc(ctx.build_info["registry_digest"][:12])}</p>'
        f'<p class="meta">fieldshift.org</p><p class="meta">© 2026 FieldShift.org</p></div>'
        '</div></footer>'
    )


def page_head(ctx, title, lead=None, crumbs=None):
    bc = ""
    if crumbs:
        lis = "".join(f'<li><a href="{ctx.href(u)}">{esc(lbl)}</a></li>' for lbl, u in crumbs)
        bc = (f'<nav class="breadcrumb" aria-label="{esc(ctx.ui("breadcrumb"))}"><ol>{lis}'
              f'<li aria-current="page">{esc(title)}</li></ol></nav>')
    lead_html = f'<p class="lead">{esc(lead)}</p>' if lead else ""
    return f'<div class="page-head"><div class="container">{bc}<h1>{esc(title)}</h1>{lead_html}</div></div>'


def section(sid, heading, body, lead=None, extra_ids=()):
    aliases = "".join(f'<span id="{esc(a)}"></span>' for a in extra_ids)
    lead_html = f'<p class="lead">{esc(lead)}</p>' if lead else ""
    hid = f"{sid}-h"
    return (f'<section class="section" id="{esc(sid)}" aria-labelledby="{esc(hid)}">{aliases}<div class="container">'
            f'<div class="section-head"><h2 id="{esc(hid)}">{esc(heading)}</h2></div>{lead_html}{body}</div></section>')


def empty(ctx):
    return f'<p class="meta">{esc(ctx.ui("no_items"))}</p>'


def entry_links(ctx, entry):
    out = []
    for lk in entry.get("links", []):
        out.append(link(ctx, lk["url"], ctx.t["links"].get(lk["label_key"], lk["label_key"]), lk.get("url_sv")))
    return f'<p class="card-links">{" ".join(out)}</p>' if out else ""


def project_card(ctx, entry, decision, heading="h3"):
    cls = "card is-preview" if decision.preview_only else "card"
    caveat = f'<p class="caveat">{esc(ctx.bi(entry["caveat"]))}</p>' if entry.get("caveat") else ""
    return (f'<article class="{cls}" id="{esc(entry["id"].lower())}">'
            f'<div class="card-meta">{maturity_badge(ctx, entry)}{kind_badge(ctx, entry.get("kind", ""))}</div>'
            f'<{heading}>{esc(ctx.bi(entry["name"]))}{preview_mark(ctx, decision)}</{heading}>'
            f'<p>{esc(ctx.bi(entry["summary"]))}</p>{caveat}{entry_links(ctx, entry)}</article>')


def programme_card(ctx, entry, decision):
    cls = "card programme is-preview" if decision.preview_only else "card programme"
    url = ctx.page_url(f"programmes/{entry['slug']}")
    return (f'<article class="{cls}" id="{esc(entry["id"].lower())}">'
            f'<p class="eyebrow">{esc(ctx.bi(entry["status_label"]))}</p>'
            f'<h3><a href="{ctx.href(url)}">{esc(ctx.bi(entry["name"]))}</a>{preview_mark(ctx, decision)}</h3>'
            f'<p>{esc(ctx.bi(entry["summary"]))}</p></article>')


def simple_card(ctx, entry, decision, body_html=""):
    cls = "card is-preview" if decision.preview_only else "card"
    url = entry.get("url_sv") if ctx.lang == "sv" and entry.get("url_sv") else entry.get("url")
    title = esc(ctx.bi(entry["name"]))
    heading = f'<a href="{ctx.href(url)}">{title}</a>' if url and not url.startswith("https://") else (
        link(ctx, url, ctx.bi(entry["name"])) if url else title)
    summary = f'<p>{esc(ctx.bi(entry["summary"]))}</p>' if entry.get("summary") else ""
    return (f'<article class="{cls}" id="{esc(entry["id"].lower())}"><h3>{heading}{preview_mark(ctx, decision)}</h3>'
            f'{summary}{body_html}</article>')
