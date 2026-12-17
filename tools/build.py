#!/usr/bin/env python3
"""Build the catalog parts of the HomeMindIL by RS site from guides.json.

The pages are hand-written HTML. Only the blocks between
    <!-- catalog:NAME -->  ...  <!-- /catalog:NAME -->
are generated, so the page stays readable and works with no JavaScript, from file://,
on GitHub Pages and as a claude.ai artifact.

It also writes the link-preview block (<!-- site:meta --> ... <!-- /site:meta -->: description,
canonical, Open Graph, favicon) into the <head> of the two site pages AND of every published
guide page, from guides.json. A guide folder copied again from its source loses the block;
running this script puts it back. The share images come from tools/og.py.

Usage (run from anywhere; stdlib only):
    python3 tools/build.py              rewrite index.html and guides/index.html in place
    python3 tools/build.py --check      exit 1 if a page is out of date (nothing written)
    python3 tools/build.py --out DIR --base https://homemindil.github.io/
                                        write a copy to DIR (pages + assets) where guide
                                        links point to BASE<slug>/ (for the review artifact)
"""
import argparse
import datetime
import html
import json
import re
import shutil
import sys
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent
PAGES = ["index.html", "guides/index.html"]
STATUSES = {"published", "coming-soon"}
HE_MONTHS = ["ינואר", "פברואר", "מרץ", "אפריל", "מאי", "יוני", "יולי", "אוגוסט", "ספטמבר", "אוקטובר", "נובמבר", "דצמבר"]
GITHUB_SVG = ('<svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 .5a11.5 11.5 0 0 0-3.64 22.41c.58.1.79-.25.79-.56v-2c-3.2.7-3.88-1.37-3.88-1.37-.52-1.33-1.28-1.69-1.28-1.69-1.04-.71.08-.7.08-.7 1.16.08 1.77 1.19 1.77 1.19 1.03 1.76 2.7 1.25 3.36.96.1-.75.4-1.25.73-1.54-2.56-.29-5.25-1.28-5.25-5.69 0-1.26.45-2.29 1.19-3.1-.12-.29-.52-1.46.11-3.05 0 0 .97-.31 3.17 1.18a11 11 0 0 1 5.77 0c2.2-1.49 3.17-1.18 3.17-1.18.63 1.59.23 2.76.11 3.05.74.81 1.19 1.84 1.19 3.1 0 4.42-2.7 5.4-5.27 5.68.41.36.78 1.06.78 2.14v3.17c0 .31.21.67.8.56A11.5 11.5 0 0 0 12 .5z"/></svg>')
ARROW_SVG = ('<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M19 12H5"/><path d="m11 6-6 6 6 6"/></svg>')

e = html.escape


def fail(msg):
    sys.exit(f"guides.json: {msg}")


def load():
    data = json.loads((SITE / "guides.json").read_text(encoding="utf-8"))
    if not data.get("site", {}).get("url", "").endswith("/"):
        fail('site.url is missing or does not end with "/"')
    ints = {i["id"]: i for i in data["integrations"]}
    for i in data["integrations"]:
        for k in ("id", "name", "title_he", "description_he", "icon", "repo", "version"):
            if not i.get(k):
                fail(f"integration {i.get('id')}: missing {k}")
        if not (SITE / i["icon"]).is_file():
            fail(f"integration {i['id']}: icon file {i['icon']} not found")
    slugs = set()
    for g in data["guides"]:
        for k in ("slug", "status", "title_he", "description_he", "icon"):
            if not g.get(k):
                fail(f"guide {g.get('slug')}: missing {k}")
        if not re.fullmatch(r"[a-z0-9-]+", g["slug"]):
            fail(f"guide {g['slug']}: slug must be lowercase letters, digits and dashes")
        if g["slug"] in slugs:
            fail(f"guide {g['slug']}: duplicate slug")
        slugs.add(g["slug"])
        if g["status"] not in STATUSES:
            fail(f"guide {g['slug']}: status must be one of {sorted(STATUSES)}")
        if g.get("integration") and g["integration"] not in ints:
            fail(f"guide {g['slug']}: unknown integration {g['integration']}")
        if not (SITE / g["icon"]).is_file():
            fail(f"guide {g['slug']}: icon file {g['icon']} not found")
        if g["status"] == "published":
            for k in ("updated", "time_he"):
                if not g.get(k):
                    fail(f"guide {g['slug']}: a published guide needs {k}")
            datetime.date.fromisoformat(g["updated"])
            if not (SITE / g["slug"] / "index.html").is_file():
                fail(f"guide {g['slug']}: published but {g['slug']}/index.html is missing (copy the guide folder first)")
            if g.get("pdf") and not (SITE / g["slug"] / g["pdf"]).is_file():
                fail(f"guide {g['slug']}: pdf {g['pdf']} not found in {g['slug']}/")
    return data, ints


def he_date(iso):
    d = datetime.date.fromisoformat(iso)
    return f"{d.day} ב{HE_MONTHS[d.month - 1]} {d.year}"


def guide_href(g, base, up):
    return f"{base}{g['slug']}/" if base else f"{up}{g['slug']}/"


def guide_card(g, ints, base, up):
    integ = ints.get(g.get("integration") or "")
    about = f'<span>לאינטגרציה <bdi>{e(integ["name"])}</bdi></span>' if integ else '<span>מדריך כללי</span>'
    icon = f'<span class="pic"><img src="{up}{e(g["icon"])}" alt="" width="56" height="56" loading="lazy"></span>'
    if g["status"] == "published":
        href = guide_href(g, base, up)
        meta = [f'<span>זמן עבודה: {e(g["time_he"])}</span>', f'<span>עודכן ב־{he_date(g["updated"])}</span>']
        links = f'<a class="btn primary" href="{e(href)}">לפתיחת המדריך {ARROW_SVG}</a>'
        if g.get("pdf"):
            links += f'<a class="btn ghost" href="{e(href + g["pdf"])}">קובץ להדפסה</a>'
        return (f'<article class="card guide" id="guide-{e(g["slug"])}">\n'
                f'  <div class="top">{icon}<div><span class="chip ok">זמין</span>\n'
                f'  <h3><a class="stretch" href="{e(href)}">{e(g["title_he"])}</a></h3></div></div>\n'
                f'  <p>{e(g["description_he"])}</p>\n'
                f'  <div class="meta">{about}{"".join(meta)}</div>\n'
                f'  <div class="links">{links}</div>\n'
                f'</article>')
    return (f'<article class="card guide soon" id="guide-{e(g["slug"])}">\n'
            f'  <div class="top">{icon}<div><span class="chip soon">בקרוב</span>\n'
            f'  <h3>{e(g["title_he"])}</h3></div></div>\n'
            f'  <p>{e(g["description_he"])}</p>\n'
            f'  <div class="meta">{about}<span>המדריך בהכנה</span></div>\n'
            f'</article>')


def integration_card(i, guides, base, up):
    g = next((g for g in guides if g["integration"] == i["id"] and g["status"] == "published"), None)
    links = ""
    if g:
        links += f'<a class="btn primary" href="{e(guide_href(g, base, up))}">למדריך ההתקנה {ARROW_SVG}</a>'
    links += f'<a class="btn ghost" href="{e(i["repo"])}" rel="noopener">{GITHUB_SVG}<span>הקוד בגיטהאב</span></a>'
    status = "" if g else '<span class="chip soon">מדריך בקרוב</span>'
    return (f'<article class="card integ" id="int-{e(i["id"])}">\n'
            f'  <div class="top"><span class="pic"><img src="{up}{e(i["icon"])}" alt="" width="56" height="56" loading="lazy"></span>'
            f'<div><h3>{e(i["title_he"])}</h3><span class="sub mono ltr">{e(i["name"])}</span></div></div>\n'
            f'  <p>{e(i["description_he"])}</p>\n'
            f'  <div class="meta"><span class="chip info">גרסה <bdi>{e(i["version"])}</bdi></span><span class="chip info">קוד פתוח</span>{status}</div>\n'
            f'  <div class="links">{links}</div>\n'
            f'</article>')


def blocks(data, ints, base, up):
    guides = data["guides"]
    order = sorted(guides, key=lambda g: (g["status"] != "published", -int((g.get("updated") or "0000-00-00").replace("-", ""))))
    pub = [g for g in guides if g["status"] == "published"]
    return {
        "guides": "\n".join(guide_card(g, ints, base, up) for g in order),
        "integrations": "\n".join(integration_card(i, guides, base, up) for i in data["integrations"]),
        "count": f'<b>{len(pub)}</b> {"מדריך זמין" if len(pub) == 1 else "מדריכים זמינים"}'
                 f' · <b>{len(data["integrations"])}</b> אינטגרציות בקוד פתוח',
    }


def render(text, parts):
    def sub(m):
        name = m.group(1)
        if name not in parts:
            fail(f"page asks for unknown block catalog:{name}")
        return f"<!-- catalog:{name} -->\n{parts[name]}\n<!-- /catalog:{name} -->"
    return re.sub(r"<!-- catalog:([a-z]+) -->.*?<!-- /catalog:\1 -->", sub, text, flags=re.S)


def meta_block(data, ints, page):
    """Head tags for link previews. page = 'index.html', 'guides/index.html' or '<slug>/index.html'."""
    site = data["site"]
    root = site["url"]
    up = "../" * page.count("/")
    src = (SITE / page).read_text(encoding="utf-8")
    title = html.unescape(re.search(r"<title>(.*?)</title>", src, re.S).group(1).strip())
    if page in site["pages"]:
        info, kind = site["pages"][page], "website"
        desc, share = info["description_he"], info["share"]
    else:
        g = next(g for g in data["guides"] if g["slug"] + "/index.html" == page)
        kind, share = "article", g.get("share") or {}
        desc = ints[g["integration"]]["description_he"] if g.get("integration") else g["description_he"]
        title = g["title_he"]
    if not share.get("image"):
        fail(f"{page}: no share.image (run tools/og.py and add it to guides.json)")
    if not (SITE / share["image"]).is_file():
        fail(f"{page}: share image {share['image']} not found (run python3 tools/og.py)")
    url = root + page[: -len("index.html")]
    alt = f'{share.get("title_he") or title} · {site["name"]}'
    tags = [
        f'<meta name="description" content="{e(desc)}">',
        f'<link rel="canonical" href="{e(url)}">',
        f'<link rel="icon" href="{up}assets/favicon.svg" type="image/svg+xml">',
        f'<meta property="og:type" content="{kind}">',
        f'<meta property="og:site_name" content="{e(site["name"])}">',
        '<meta property="og:locale" content="he_IL">',
        f'<meta property="og:title" content="{e(title)}">',
        f'<meta property="og:description" content="{e(desc)}">',
        f'<meta property="og:url" content="{e(url)}">',
        f'<meta property="og:image" content="{e(root + share["image"])}">',
        '<meta property="og:image:type" content="image/png">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        f'<meta property="og:image:alt" content="{e(alt)}">',
        '<meta name="twitter:card" content="summary_large_image">',
    ]
    return "<!-- site:meta -->\n" + "\n".join(tags) + "\n<!-- /site:meta -->"


def with_meta(text, block):
    if "<!-- site:meta -->" in text:
        return re.sub(r"<!-- site:meta -->.*?<!-- /site:meta -->", lambda m: block, text, flags=re.S)
    return re.sub(r"(<title>.*?</title>\n)", lambda m: m.group(1) + block + "\n", text, count=1, flags=re.S)


MORE_CSS = ("<style>.sm{padding:clamp(28px,4vw,56px) max(5vw,16px);border-top:1px solid var(--line)}.sm .in{max-width:1080px;margin:0 auto}"
            ".sm h2{font-size:clamp(22px,2.6vw,28px);margin:0 0 14px}.sm ul{list-style:none;margin:0;padding:0;display:grid;"
            "grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr));gap:12px}"
            ".sm li a{display:flex;gap:12px;align-items:center;background:var(--paper);border:1px solid var(--line);border-radius:16px;"
            "padding:12px 14px;color:var(--ink);text-decoration:none;font-weight:700;line-height:1.35;min-height:64px}"
            ".sm li a:hover{border-color:var(--indigo)}.sm li img{flex:none;width:40px;height:40px;border-radius:11px}"
            ".sm p{margin:16px 0 0;color:var(--muted);font-size:15.5px}@media print{.sm{display:none}}</style>")


def more_block(data, ints, page):
    """'More guides' + where to report a problem, placed before the footer of a guide page."""
    me = next(g for g in data["guides"] if g["slug"] + "/index.html" == page)
    others = [g for g in data["guides"] if g["status"] == "published" and g is not me]
    items = "\n".join(f'  <li><a href="../{e(g["slug"])}/"><img src="../{e(g["icon"])}" alt="" width="40" height="40" loading="lazy">'
                      f'<span>{e(g["title_he"])}</span></a></li>' for g in others)
    ask = ""
    if me.get("integration"):
        repo = ints[me["integration"]]["repo"]
        ask = (f'\n <p>נתקעתם, או מצאתם טעות במדריך? אפשר לפתוח דיווח בעמוד הקוד של האינטגרציה: '
               f'<a href="{e(repo)}/issues">דיווח בגיטהאב</a>.</p>')
    return (f'<!-- site:more -->\n{MORE_CSS}\n<section class="sm" aria-label="עוד מדריכים"><div class="in">\n'
            f' <h2>עוד מדריכים באתר</h2>\n <ul>\n{items}\n </ul>{ask}\n'
            f' <p><a href="../">לכל המדריכים והאינטגרציות</a></p>\n</div></section>\n<!-- /site:more -->')


def with_more(text, block):
    if "<!-- site:more -->" in text:
        return re.sub(r"<!-- site:more -->.*?<!-- /site:more -->", lambda m: block, text, flags=re.S)
    if text.count('<footer class="band foot">') != 1:
        fail("guide page has no single <footer class=\"band foot\"> to place the more-guides block before")
    return text.replace('<footer class="band foot">', block + "\n" + '<footer class="band foot">')


def sitemap(data):
    urls = [(data["site"]["url"], ""), (data["site"]["url"] + "guides/", "")]
    urls += [(data["site"]["url"] + g["slug"] + "/", g["updated"]) for g in data["guides"] if g["status"] == "published"]
    rows = "\n".join(f"  <url><loc>{e(u)}</loc>{f'<lastmod>{d}</lastmod>' if d else ''}</url>" for u, d in urls)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + rows + "\n</urlset>\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--base", default="")
    a = ap.parse_args()
    if a.base and not a.out:
        sys.exit("--base is only for --out copies; the site itself uses relative links")
    data, ints = load()
    stale = []
    guide_pages = [g["slug"] + "/index.html" for g in data["guides"] if g["status"] == "published"]
    for page in PAGES + guide_pages:
        up = "../" * page.count("/")
        src = (SITE / page).read_text(encoding="utf-8")
        new = with_meta(src, meta_block(data, ints, page))
        if page in PAGES:
            new = render(new, blocks(data, ints, a.base, up))
        elif a.out:
            continue
        else:
            new = with_more(new, more_block(data, ints, page))
        if a.out:
            dst = Path(a.out) / page
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(new, encoding="utf-8")
        elif new != src:
            if a.check:
                stale.append(page)
            else:
                (SITE / page).write_text(new, encoding="utf-8")
                print(f"updated {page}")
    if not a.out:
        extra = {"sitemap.xml": sitemap(data), "robots.txt": f"User-agent: *\nAllow: /\nSitemap: {data['site']['url']}sitemap.xml\n"}
        for name, body in extra.items():
            f = SITE / name
            if not f.is_file() or f.read_text(encoding="utf-8") != body:
                if a.check:
                    stale.append(name)
                else:
                    f.write_text(body, encoding="utf-8")
                    print(f"updated {name}")
    if a.out:
        shutil.copytree(SITE / "assets", Path(a.out) / "assets", dirs_exist_ok=True)
        print(f"wrote copy to {a.out} (guide links -> {a.base or 'relative'})")
    if stale:
        sys.exit(f"out of date, run python3 tools/build.py: {', '.join(stale)}")
    if not a.out and not stale:
        print("catalog OK")


if __name__ == "__main__":
    main()
