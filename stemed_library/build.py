"""Build the STEMEd+ Library site from data/library.json (see fetch.py):

* index.html: search and browse every work (cards written into the page, so search engines and visitors without
  JavaScript see them too; the page's script filters and sorts those same cards).
* c/<slug>/index.html: one page per subcollection, with its works and an "Add your work to this collection" button
  that opens the deposit form set to it.
* feed.xml: the newest works, for the Digest and feed readers.

    python -m stemed_library.build data/library.json OUT_DIR
"""

import datetime as dt
import json
import shutil
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
URL = "https://stemedplus.github.io/stemed-library/"
DEPOSIT = "https://stemedplus.github.io/stemed-start-here/add-a-work/"  # the Add a Work guide (the deposit tool is offline)
FEED_SIZE = 50


def e(s) -> str:
    return escape(str(s or ""), quote=True)


def authors(names: list[str]) -> str:
    if len(names) > 6:
        return ", ".join(names[:5]) + f", and {len(names) - 5} more"
    return ", ".join(names[:-1]) + (" and " if len(names) > 1 else "") + (names[-1] if names else "")


def card(w: dict, titles: dict, base: str) -> str:
    """One work as a card. data-* attributes are what the page's script filters and sorts on."""
    words = " ".join([w["title"], " ".join(w["creators"]), " ".join(w["keywords"]), w["description"], w["journal"],
                      w["type"]]).lower()
    chips = "".join(f'<a class="chip" href="{base}c/{e(s)}/">{e(titles.get(s, s))}</a>' for s in w["collections"])
    meta = " · ".join(x for x in [w["type"] or w["kind"], w["year"], w["journal"]] if x)
    access = ('<span class="acc free">Free to download</span>' if w["file"]
              else '<span class="acc link">Record and link</span>')
    return (f'<article class="work" data-kind="{e(w["kind"])}" data-year="{e(w["year"])}" '
            f'data-cols="{e(" ".join(w["collections"]))}" data-file="{1 if w["file"] else 0}" '
            f'data-added="{e(w["added"])}" data-date="{e(w["date"])}" data-title="{e(w["title"].lower())}" '
            f'data-text="{e(words)}">'
            f'<h3><a href="{e(w["url"])}" target="_blank" rel="noopener" data-goatcounter-click="library-open-work">{e(w["title"])}'
            f'<span class="ext" aria-label="(opens in a new tab)"> ↗</span></a></h3>'
            f'<p class="by">{e(authors(w["creators"]))}</p>'
            f'<p class="meta">{e(meta)} {access}</p>'
            + (f'<p class="desc">{e(w["description"])}</p>' if w["description"] else "")
            + (f'<p class="chips">{chips}</p>' if chips else "")
            + "</article>")


FEATURED = Path(__file__).resolve().parent / "featured.json"


def featured(data: dict, config: dict | None = None) -> list[dict]:
    """The subcollections to show as cards: the ones named in featured.json, in order, else those with the most works."""
    config = config if config is not None else json.loads(FEATURED.read_text())
    by_slug = {c["slug"]: c for c in data["collections"]}
    named = [by_slug[s] for s in config.get("featured") or [] if s in by_slug]
    if named:
        return named
    ranked = sorted((c for c in data["collections"] if c.get("count")), key=lambda c: (-c["count"], c["title"].lower()))
    return ranked[: int(config.get("how_many") or 6)]


def initials(title: str) -> str:
    words = [w for w in title.replace("+", " ").split() if w[:1].isalpha() and w.lower() not in {"of", "the", "and", "in", "for", "from"}]
    return "".join(w[0] for w in words[:2]).upper() or "S+"


def icon(c: dict, base: str) -> str:
    """A collection's small picture: its own logo from Knowledge Commons Works, or its initials."""
    if c.get("logo"):
        return f'<span class="ic"><img src="{base}logos/{e(c["logo"])}" alt="" loading="lazy"></span>'
    return f'<span class="ic mono-s" aria-hidden="true">{e(initials(c["title"]))}</span>'


def showcase_card(c: dict, data: dict, base: str) -> str:
    """A subcollection as a card: logo (or initials), name, description, how many works, the newest, and two buttons."""
    works = sorted((w for w in data["works"] if c["slug"] in w["collections"]), key=lambda w: w["added"], reverse=True)
    pic = (f'<img src="{base}logos/{e(c["logo"])}" alt="" loading="lazy">' if c.get("logo")
           else f'<span class="mono" aria-hidden="true">{e(initials(c["title"]))}</span>')
    desc = c.get("description", "")
    newest = (f'<p class="newest">Newest: <a href="{e(works[0]["url"])}" target="_blank" rel="noopener">'
              f'{e(works[0]["title"])}</a></p>') if works else ""
    add = (f'<a class="btn small" href="{DEPOSIT}?collection={e(c["slug"])}" '
           f'data-goatcounter-click="library-featured-add-{e(c["slug"])}">Add your work</a>'
           if c.get("open", True) else "")
    return (f'<article class="show"><div class="pic">{pic}</div><div class="body">'
            f'<h3><a href="{base}c/{e(c["slug"])}/">{e(c["title"])}</a></h3>'
            f'<p class="n">{len(works)} work{"" if len(works) == 1 else "s"}</p>'
            + (f'<p class="d">{e(desc)}</p>' if desc else "") + newest
            + f'<p class="acts"><a class="btn line small" href="{base}c/{e(c["slug"])}/">Browse</a>{add}</p></div></article>')


def index_page(template: str, data: dict) -> str:
    cols, works = data["collections"], data["works"]
    titles = {c["slug"]: c["title"] for c in cols}
    tiles = "".join(f'<a class="tile" href="c/{e(c["slug"])}/">{icon(c, "")}<span class="tt"><strong>{e(c["title"])}</strong>'
                    f'<span>{c["count"]} work{"" if c["count"] == 1 else "s"}</span></span></a>' for c in cols)
    col_opts = "".join(f'<option value="{e(c["slug"])}">{e(c["title"])}</option>' for c in cols)
    kinds = sorted({w["kind"] for w in works})
    kind_opts = "".join(f'<option value="{e(k)}">{e(k)}</option>' for k in kinds)
    years = sorted({w["year"] for w in works if w["year"]}, reverse=True)
    year_opts = "".join(f'<option value="{e(y)}">{e(y)} or later</option>' for y in years)
    show = "".join(showcase_card(c, data, "") for c in featured(data))
    return (template.replace("<!--COUNT-->", str(len(works))).replace("<!--SHOWCASE-->", show)
            .replace("<!--TILES-->", tiles).replace("<!--COLLECTION_OPTIONS-->", col_opts)
            .replace("<!--KIND_OPTIONS-->", kind_opts).replace("<!--YEAR_OPTIONS-->", year_opts)
            .replace("<!--WORKS-->", "".join(card(w, titles, "") for w in works)))


def collection_page(template: str, c: dict, data: dict) -> str:
    titles = {x["slug"]: x["title"] for x in data["collections"]}
    works = [w for w in data["works"] if c["slug"] in w["collections"]]
    add = (f'<a class="btn" href="{DEPOSIT}?collection={e(c["slug"])}" '
           f'data-goatcounter-click="collection-add-{e(c["slug"])}">Add your work to this collection</a>'
           if c.get("open", True) else '<span class="hint">This collection isn\'t taking new deposits.</span>')
    site = (f'<a class="btn line" href="{e(c["website"])}">Visit its website</a>'
            if c.get("website") and "stemed-library/c/" not in c["website"] else "")
    logo = f'<img class="logo" src="../../logos/{e(c["logo"])}" alt="">' if c.get("logo") else ""
    listing = "".join(card(w, titles, "../../") for w in works) or \
        '<p class="empty">No works yet. Be the first to add one.</p>'
    return (template.replace("<!--LOGO-->", logo).replace("<!--TITLE-->", e(c["title"])).replace("<!--DESCRIPTION-->", e(c.get("description", "")))
            .replace("<!--COUNT-->", f'{len(works)} work{"" if len(works) == 1 else "s"}')
            .replace("<!--ADD-->", add).replace("<!--SITE-->", site)
            .replace("<!--WORKS-->", listing))


def feed(data: dict, now: dt.datetime | None = None) -> str:
    now = now or dt.datetime.now(dt.timezone.utc)
    items = []
    for w in sorted(data["works"], key=lambda w: w["added"], reverse=True)[:FEED_SIZE]:
        when = dt.datetime.strptime(w["added"], "%Y-%m-%d").replace(tzinfo=dt.timezone.utc) if w["added"] else now
        desc = " · ".join(x for x in [authors(w["creators"]), w["type"], w["year"]] if x)
        items.append(f"<item><title>{e(w['title'])}</title><link>{e(w['url'])}</link><guid>{e(w['url'])}</guid>"
                     f"<pubDate>{when.strftime('%a, %d %b %Y %H:%M:%S +0000')}</pubDate>"
                     f"<description>{e(desc)}</description></item>")
    return ('<?xml version="1.0" encoding="utf-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>'
            f'<title>STEMEd+ Library: new works</title><link>{URL}</link>'
            f'<atom:link href="{URL}feed.xml" rel="self" type="application/rss+xml"/>'
            '<description>Works newly added to the STEMEd+ Library on STEMEd+ Commons.</description>'
            f'<lastBuildDate>{now.strftime("%a, %d %b %Y %H:%M:%S +0000")}</lastBuildDate>'
            + "".join(items) + "</channel></rss>\n")


def build(data: dict, out: Path, logos: Path | None = None) -> None:
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(SITE, out, ignore=shutil.ignore_patterns("collection.html"))
    if logos and logos.is_dir():
        shutil.copytree(logos, out / "logos")
    (out / "index.html").write_text(index_page((SITE / "index.html").read_text(), data))
    template = (SITE / "collection.html").read_text()
    for c in data["collections"]:
        page = out / "c" / c["slug"]
        page.mkdir(parents=True, exist_ok=True)
        (page / "index.html").write_text(collection_page(template, c, data))
    (out / "feed.xml").write_text(feed(data))
    (out / "library.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    # The subcollections taking deposits, for the Add a Work helper's "which collection?" menu.
    (out / "collections.json").write_text(json.dumps(
        [{"slug": c["slug"], "title": c["title"]} for c in data["collections"] if c.get("open", True) and c.get("slug")],
        ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    src = Path(sys.argv[1])
    build(json.loads(src.read_text()), Path(sys.argv[2] if len(sys.argv) > 2 else "_site"), src.parent / "logos")
