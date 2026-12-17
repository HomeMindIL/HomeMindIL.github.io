#!/usr/bin/env python3
"""Render the share images (link previews, 1200x630 PNG) of the site from guides.json.

Each page that has a "share" block with pill_he / title_he / sub_he gets assets/og/<name>.png.
The picture is the brand canvas (blobs + dot grid), the HomeMindIL by RS mark, the product icon
and the text. Needs Google Chrome (headless) and an internet connection for the Heebo font.

Usage:  python3 tools/og.py            render every image
        python3 tools/og.py kriza      render only images whose file name contains "kriza"
Then run python3 tools/build.py, look at the PNGs, and commit them.
"""
import html
import json
import subprocess
import sys
import tempfile
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
W, H = 1200, 630
MARK = ('<svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M3 11.5 12 4l9 7.5"/><path d="M5.5 10v9.5h13V10"/><circle cx="12" cy="14.5" r="2.2"/></svg>')

PAGE = """<!doctype html><html lang="he"><head><meta charset="utf-8">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Heebo:wght@500;600;700;800;900&display=swap">
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{width:{W}px;height:{H}px;overflow:hidden}}
body{{position:relative;font-family:Heebo,sans-serif;background:#F5F7FC;color:#14213D}}
.blob{{position:absolute;border-radius:50%;filter:blur(90px);opacity:.55}}
.b1{{width:560px;height:560px;background:#C7CCFF;top:-230px;left:-170px}}
.b2{{width:520px;height:520px;background:#B8F0E4;bottom:-270px;right:-130px}}
.b3{{width:340px;height:340px;background:#E6D9FF;top:150px;left:200px;opacity:.5}}
.grid{{position:absolute;inset:0;background-image:radial-gradient(#14213D14 1.6px,transparent 1.6px);background-size:36px 36px;-webkit-mask-image:linear-gradient(180deg,#000 0%,transparent 80%)}}
.brand{{position:absolute;top:44px;right:64px;display:flex;align-items:center;gap:14px;font-weight:800;font-size:30px;direction:ltr}}
.logo{{width:52px;height:52px;border-radius:16px;background:linear-gradient(135deg,#5B5BF0,#22C3A6);display:grid;place-items:center;box-shadow:0 10px 30px #5B5BF040}}
.logo svg{{width:30px;height:30px}}
.il{{color:#4B4BE0}}.by{{font-size:.62em;font-weight:600;color:#56627F;margin-left:8px}}
.pic{{position:absolute;left:84px;top:150px;width:300px;height:300px;transform:rotate(-4deg);filter:drop-shadow(0 30px 50px #14213D33)}}
.pic img{{display:block;width:100%;height:100%;border-radius:66px}}
.pic .big{{width:100%;height:100%;border-radius:76px;background:linear-gradient(135deg,#5B5BF0,#22C3A6);display:grid;place-items:center}}
.pic .big svg{{width:180px;height:180px}}
.copy{{position:absolute;right:64px;top:170px;width:700px;direction:rtl;text-align:right}}
.pill{{display:inline-flex;align-items:center;gap:10px;background:#fff;border:1px solid #E3E8F4;border-radius:999px;padding:9px 22px;font-size:24px;font-weight:600;color:#56627F;box-shadow:0 6px 20px #14213D0d}}
.pill i{{width:11px;height:11px;border-radius:50%;background:#22C3A6}}
h1{{font-size:{size}px;line-height:1.08;font-weight:900;letter-spacing:-1px;margin-top:22px;padding-bottom:8px;background:linear-gradient(90deg,#22C3A6,#8B5CF6 45%,#5B5BF0);-webkit-background-clip:text;color:transparent}}
.sub{{font-size:35px;line-height:1.3;color:#14213D;font-weight:600;margin-top:14px}}
.url{{position:absolute;left:84px;bottom:44px;direction:ltr;font-size:24px;font-weight:700;color:#4B4BE0;background:#fff;border:1px solid #E3E8F4;border-radius:14px;padding:8px 18px;box-shadow:0 6px 18px #14213D0d}}
</style></head><body>
<div class="blob b1"></div><div class="blob b2"></div><div class="blob b3"></div><div class="grid"></div>
<div class="brand"><div class="logo">{mark}</div><span>HomeMind<span class="il">IL</span><span class="by">by RS</span></span></div>
<div class="pic">{pic}</div>
<div class="copy"><span class="pill"><i></i>{pill}</span><h1>{title}</h1><div class="sub">{sub}</div></div>
<div class="url">homemindil.github.io</div>
</body></html>"""


def jobs():
    data = json.loads((SITE / "guides.json").read_text(encoding="utf-8"))
    for page in data["site"]["pages"].values():
        if page.get("share", {}).get("title_he"):
            yield page["share"], None
    for g in data["guides"]:
        if g.get("status") == "published" and g.get("share", {}).get("title_he"):
            yield g["share"], g["icon"]


def render(share, icon, tmp):
    out = SITE / share["image"]
    out.parent.mkdir(parents=True, exist_ok=True)
    pic = f'<img src="{(SITE / icon).as_uri()}" alt="">' if icon else f'<div class="big">{MARK}</div>'
    title = share["title_he"]
    size = 120 if len(title) <= 6 else 100 if len(title) <= 11 else 70
    page = PAGE.format(W=W, H=H, mark=MARK, pic=pic, size=size, pill=html.escape(share["pill_he"]),
                       title=html.escape(title), sub=html.escape(share["sub_he"]))
    src = Path(tmp) / (out.stem + ".html")
    src.write_text(page, encoding="utf-8")
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--window-size={W},{H}",
                    "--virtual-time-budget=6000", f"--screenshot={out}", src.as_uri()],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"rendered {share['image']} ({out.stat().st_size // 1024} KB)")


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else ""
    with tempfile.TemporaryDirectory() as tmp:
        for share, icon in jobs():
            if only in share["image"]:
                render(share, icon, tmp)


if __name__ == "__main__":
    main()
