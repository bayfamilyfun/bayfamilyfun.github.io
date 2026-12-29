"""Makes one small page per place, p/<name>.html, so a shared link shows that place in WhatsApp and other apps.

Apps that draw a link preview only read the tags at the top of a page and never see what follows a # in an address.
So bayfamilyfun.github.io/p/happy-hollow holds the place's name, a short text and a picture, and sends people straight on to the site.

Reads the places packed in index.html and what changed since from the site's own public answer, the same one every visitor's browser gets.
Run by .github/workflows/place-pages.yml twice an hour, and with every new version of the site: python3 -I tools/place_pages.py
"""
import html, json, os, re, sys, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "p")
SITE = "https://bayfamilyfun.github.io/"
FROM = "מתוך המלצות הקהילה לפעילויות עם ילדים"
HEB = re.compile("[\u05d0-\u05ea]")

PAGE = """<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="robots" content="noindex">
<meta name="description" content="{text}">
<meta property="og:site_name" content="Bay Family Fun">
<meta property="og:type" content="website">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{text}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{image}">
<meta property="og:image:width" content="{w}">
<meta property="og:image:height" content="{h}">
<meta name="twitter:card" content="summary_large_image">
<meta name="referrer" content="no-referrer">
<link rel="canonical" href="{url}">
<link rel="icon" href="/favicon.ico" sizes="32x32">
<style>:root{{color-scheme:light dark}}body{{margin:0;padding:24px;background:light-dark(#fefbf5,#141c1e);font:18px Arial,sans-serif}}</style>
<script>if(!/facebookexternalhit|Twitterbot/i.test(navigator.userAgent))location.replace('/'+location.search+'#place-{slug}')</script>
</head>
<body><noscript><a href="/#place-{slug}">{title}</a></noscript></body>
</html>
"""


def packed():
    """The places, cities and translations inside index.html, and the address of the script that has the changes"""
    with open(os.path.join(ROOT, "index.html"), encoding="utf-8") as f:
        page = f.read()
    at = page.index("window.BUNDLE=") + len("window.BUNDLE=")
    url = re.search(r'window\.SEND_URL="(https://script\.google\.com/macros/s/[\w-]+/exec)"', page)
    return json.JSONDecoder().raw_decode(page, at)[0], url and url[1]


def answer(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        d = json.load(r)
    if not (d.get("ok") and isinstance(d.get("entries"), list) and isinstance(d.get("hidden"), list) and d["entries"]):
        raise ValueError("not a full answer")
    return d


def places(bundle, d):
    """Same as apply() in the page: the packed places with the changes on top, without the hidden ones"""
    all_ = {e["id"]: dict(e) for e in bundle["data.json"]["entries"]}
    for e in d["entries"]:
        all_[e["id"]] = {**all_.get(e["id"], {}), **e}
    return [e for i, e in sorted(all_.items()) if i not in d["hidden"]]


def where(e, cities):
    if e.get("br"):
        return f"{len(e['br'])} " + ("מקומות" if e.get("pl") else "סניפים")
    c = cities.get(e.get("city"))
    if not c:
        return e.get("city") or ""
    big = cities.get(c.get("of"))
    return ("ליד " if e.get("near") else "") + c["he"] + (", " + big["he"] if big and not e.get("near") and big["he"] not in c["he"] else "")


def short(s, n):
    s = re.sub(r"\s+", " ", re.sub(r"https?://\S+", "", s)).strip()
    return s if len(s) <= n else re.sub(r"[\s,.;:(\-–]+$", "", s[:n].rsplit(" ", 1)[0]) + "…"


def icon(e, have):
    """Same choice as icOf() in the page"""
    n, cats = f"{e['name']} {e.get('alt') or ''}", e.get("cats") or []
    k = e.get("ic")
    if not k and re.search("pumpkin|דלעת|דלעות", n, re.I):
        k = "pumpkin"
    if not k and re.search(r"\bfarms?\b|חוות|חווה", n, re.I) and not {"winery", "food"} & set(cats):
        k = "barn"
    k = k or next((c for c in cats if c != "seasonal"), cats[0] if cats else "")
    return k if k in have else next((c for c in cats if c in have), None)


def picture(e, photos, have):
    """The place's first wide photo, else its first one, else its drawing, else the site's own picture"""
    live = [p for p in photos.get(str(e["id"]), []) if re.fullmatch(r"\w{8,9}", str(p[0])) and p[2] >= 300]
    if live:
        p = next((p for p in live if p[2] > p[3]), live[0])
        return f"{SITE}userphotos/{e['id']}/{p[0]}.jpg", int(p[2]), int(p[3])
    k = icon(e, have)
    return (f"{SITE}p/img/{k}.png" if k else SITE + "preview-logo.png"), 1200, 630


def main():
    bundle, url = packed()
    d = answer(url)
    cities = {c["en"]: c for c in bundle["data.json"]["cities"]}
    tr = {**bundle.get("tr.json", {}), **d.get("tr", {})}
    have = {f[:-4] for f in os.listdir(os.path.join(OUT, "img")) if f.endswith(".png")}
    new = {}
    for e in places(bundle, d):
        slug = str(e.get("slug") or e["id"])
        if not re.fullmatch(r"[a-z0-9-]{1,80}", slug):
            print("skipped, odd name:", slug)
            continue
        said = e.get("desc") or ""
        said = tr[said] if HEB.search(tr.get(said) or "") else said
        text = " · ".join(x for x in (where(e, cities), short(said, 120) or FROM) if x)
        image, w, h = picture(e, d.get("photos") or {}, have)
        q = html.escape
        new[slug + ".html"] = PAGE.format(title=q(e["name"]), text=q(text), url=f"{SITE}p/{slug}", image=q(image), w=w, h=h, slug=slug)
    old = {f for f in os.listdir(OUT) if f.endswith(".html")}
    gone = old - set(new)
    if len(gone) > 10 and len(gone) > len(old) // 10:
        sys.exit(f"{len(gone)} pages would go away at once, so nothing was changed")
    n = 0
    for f in gone:
        os.remove(os.path.join(OUT, f))
    for f, x in new.items():
        path = os.path.join(OUT, f)
        if os.path.exists(path) and open(path, encoding="utf-8").read() == x:
            continue
        with open(path, "w", encoding="utf-8") as o:
            o.write(x)
        n += 1
    print(f"{len(new)} places, {n} written, {len(gone)} removed")


main()
