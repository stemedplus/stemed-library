"""Read the STEMEd+ Library's works and subcollections from Knowledge Commons Works' public API.

* Works: GET /api/communities/<id>/records, 100 per page, newest first, for the Library and for each of its
  subcollections. Works deposited in a subcollection before the Library and its subcollections were linked aren't
  in the Library's own list, so every subcollection is read too; a work in several lists appears once.
* Subcollections: GET /api/communities/<library id>/subcommunities.

Only public metadata is read, the same way KC Works' own collection pages show it. Each work is cut down to what
the search page needs. If KC Works doesn't answer, the build keeps the last good copy.

    python -m stemed_library.fetch data/library.json
"""

import html
import json
import re
import sys
import urllib.request
from pathlib import Path

API = "https://works.hcommons.org/api/communities/"
LIBRARY = "stemedplus"
RECORD_PAGE = "https://works.hcommons.org/records/"
MAX_PAGES = 100

#: KC Works' top-level kinds of work, in the words the page shows.
KINDS = {"textDocument": "Text", "instructionalResource": "Teaching material", "dataset": "Data set",
         "presentation": "Presentation or poster", "image": "Image", "audiovisual": "Audio or video",
         "software": "Software", "other": "Other"}


def _get(url: str):
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "STEMEd-library/0.1"})
    with urllib.request.urlopen(req, timeout=60) as r:  # noqa: S310 - fixed https host
        return json.loads(r.read())


def _text(value, limit=0) -> str:
    t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(value or "")))).strip()
    t = re.sub(r"\s+([.,;:!?)])", r"\1", t)
    return (t[:limit].rsplit(" ", 1)[0] + "…") if limit and len(t) > limit else t


def person(c: dict) -> str:
    p = c.get("person_or_org") or {}
    if p.get("type") == "personal" and (p.get("given_name") or p.get("family_name")):
        return f"{p.get('given_name', '')} {p.get('family_name', '')}".strip()
    name = p.get("name", "")
    if p.get("type") == "personal" and "," in name:  # "Family, Given"
        fam, giv = [s.strip() for s in name.split(",", 1)]
        return f"{giv} {fam}".strip()
    return name


def work(rec: dict, sub_slugs: set[str]) -> dict:
    """The search page's view of one KC Works record."""
    m = rec.get("metadata") or {}
    rtype = (m.get("resource_type") or {})
    rid = rtype.get("id", "")
    title_obj = rtype.get("title") or {}
    entries = ((rec.get("parent") or {}).get("communities") or {}).get("entries") or []
    files = rec.get("files") or {}
    access = (rec.get("access") or {}).get("files", "public")
    tags = (rec.get("custom_fields") or {}).get("kcr:user_defined_tags") or []
    subjects = [s.get("subject") or (s.get("title") or {}).get("en", "") for s in m.get("subjects") or []]
    journal = ((rec.get("custom_fields") or {}).get("journal:journal") or {}).get("title", "")
    return {
        "id": rec.get("id", ""),
        "url": (rec.get("links") or {}).get("self_html") or RECORD_PAGE + rec.get("id", ""),
        "title": _text(m.get("title")),
        "date": str(m.get("publication_date") or "")[:10],
        "year": str(m.get("publication_date") or "")[:4],
        "kind": KINDS.get(rid.split("-")[0], "Other"),
        "type": title_obj.get("en", "") if isinstance(title_obj, dict) else str(title_obj),
        "creators": [n for n in (person(c) for c in m.get("creators") or []) if n][:30],
        "description": _text(m.get("description"), 400),
        "keywords": list(dict.fromkeys(k for k in [*tags, *subjects] if k))[:15],
        "journal": _text(journal),
        "doi": ((rec.get("pids") or {}).get("doi") or {}).get("identifier", ""),
        "file": bool(files.get("enabled")) and access == "public",
        "collections": [e.get("slug") for e in entries if e.get("slug") in sub_slugs],
        "added": str(rec.get("created") or "")[:10],
    }


def subcollections(get=_get) -> tuple[str, list[dict]]:
    lib = get(API + LIBRARY)
    page = get(API + lib["id"] + "/subcommunities?size=100")
    out = []
    for c in (page.get("hits") or {}).get("hits") or []:
        md = c.get("metadata") or {}
        out.append({"id": c["id"], "slug": c.get("slug", ""), "title": md.get("title", c.get("slug", "")),
                    "description": _text(md.get("description"), 600),
                    "website": md.get("website", ""),
                    "logo_url": (c.get("links") or {}).get("logo", ""),
                    "open": (c.get("access") or {}).get("record_submission_policy", "open") == "open"})
    out.sort(key=lambda c: c["title"].lower())
    return lib["id"], out


def fetch(get=_get) -> dict:
    lib_id, subs = subcollections(get)
    slugs = {s["slug"] for s in subs}
    seen: dict[str, dict] = {}
    for cid in [lib_id] + [s["id"] for s in subs]:
        url, pages = f"{API}{cid}/records?size=100&sort=newest&page=1", 0
        while url and pages < MAX_PAGES:
            page = get(url)
            for r in (page.get("hits") or {}).get("hits") or []:
                if r.get("id") and r["id"] not in seen:
                    seen[r["id"]] = work(r, slugs)
            url, pages = (page.get("links") or {}).get("next"), pages + 1
    works = sorted(seen.values(), key=lambda w: w["added"], reverse=True)
    if not works:
        raise ValueError("KC Works returned no works")
    counts = {s["slug"]: 0 for s in subs}
    for w in works:
        for s in w["collections"]:
            counts[s] += 1
    for s in subs:
        s["count"] = counts[s["slug"]]
    return {"library": {"id": lib_id, "slug": LIBRARY}, "collections": subs, "works": works}


LOGO_TYPES = {"image/png": ".png", "image/jpeg": ".jpg", "image/gif": ".gif", "image/webp": ".webp", "image/svg+xml": ".svg"}


def _get_bytes(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": "STEMEd-library/0.1"})
    with urllib.request.urlopen(req, timeout=60) as r:  # noqa: S310 - KC Works' own logo links
        return r.headers.get_content_type(), r.read(2_000_000)


def logos(data: dict, folder: Path, get_bytes=_get_bytes) -> None:
    """Save each subcollection's logo (if it has one) as folder/<slug>.<ext>, and note the file in data."""
    folder.mkdir(parents=True, exist_ok=True)
    for c in data["collections"]:
        c.pop("logo", None)
        url = c.get("logo_url", "")
        if not url.startswith("https://works.hcommons.org/"):
            continue
        try:
            ctype, body = get_bytes(url)
        except Exception:  # noqa: BLE001 - no logo, or KC Works didn't answer: the card shows the initials instead
            continue
        ext = LOGO_TYPES.get(ctype)
        if ext and body:
            (folder / (c["slug"] + ext)).write_bytes(body)
            c["logo"] = c["slug"] + ext


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "data/library.json")
    try:
        data = fetch()
    except Exception as e:  # noqa: BLE001 - any failure keeps the last good copy
        print(f"Kept the last good copy: {e}", file=sys.stderr)
        sys.exit(0)
    out.parent.mkdir(parents=True, exist_ok=True)
    logos(data, out.parent / "logos")
    out.write_text(json.dumps(data, ensure_ascii=False, indent=0))
    print(f"{len(data['works'])} works, {len(data['collections'])} subcollections")
