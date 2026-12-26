import datetime as dt
import json
import re
import tempfile
import unittest
from pathlib import Path

from stemed_library import build, fetch

API = json.loads((Path(__file__).resolve().parent / "fixtures" / "api.json").read_text())


OLD = {"hits": {"hits": [dict(API["page2"]["hits"]["hits"][0], id="old01", created="2024-05-01T10:00:00+00:00",
                               links={"self_html": "https://works.hcommons.org/records/old01"},
                               parent={"communities": {"entries": [{"slug": "stemedplus-data"}]}})]}, "links": {}}


def fake_get(url):
    if url.endswith("/communities/stemedplus"):
        return API["library"]
    if "/subcommunities" in url:
        return API["subcommunities"]
    if "/communities/s3/records" in url:  # STEMEdplus Data: one old work only it lists, and one also in the Library
        return {"hits": {"hits": [OLD["hits"]["hits"][0], API["page1"]["hits"]["hits"][1]]}, "links": {}}
    if "/communities/lib-id/records" not in url:
        return {"hits": {"hits": []}, "links": {}}
    return API["page2"] if "page=2" in url else API["page1"]


DATA = fetch.fetch(fake_get)


class Fetch(unittest.TestCase):
    def test_works_from_every_page(self):
        self.assertEqual([w["id"] for w in DATA["works"]], ["aaaa1", "aaaa2", "aaaa3", "old01"])

    def test_works_only_a_subcollection_lists_are_found_once(self):
        old = [w for w in DATA["works"] if w["id"] == "old01"]
        self.assertEqual(len(old), 1)
        self.assertEqual(old[0]["collections"], ["stemedplus-data"])
        self.assertEqual([w["id"] for w in DATA["works"]].count("aaaa2"), 1)

    def test_a_work(self):
        w = DATA["works"][0]
        self.assertEqual(w["url"], "https://works.hcommons.org/records/aaaa1")
        self.assertEqual(w["creators"], ["Ana Ruiz", "Ben Kowalski"])  # "Family, Given" turned round
        self.assertEqual((w["kind"], w["type"], w["year"], w["added"]), ("Text", "Journal article", "2025", "2026-12-18"))
        self.assertEqual(w["description"], "We measured love for ice cream & found it rose with temperature.")
        self.assertEqual(w["journal"], "Journal of Frozen Desserts Education")
        self.assertFalse(w["file"])
        self.assertEqual(w["collections"], ["humetainstrumentlibrary"])  # the Library itself isn't listed

    def test_subcollections_counted_and_sorted(self):
        cols = DATA["collections"]
        self.assertEqual([c["slug"] for c in cols], ["cisgsnewsletters", "humetainstrumentlibrary", "stemedplus-data"])
        self.assertEqual([c["count"] for c in cols], [0, 2, 2])
        self.assertEqual(cols[1]["description"], "Instruments described with HuMeta.")
        self.assertFalse(cols[0]["open"])

    def test_no_works_is_a_failure_so_the_last_copy_is_kept(self):
        empty = lambda url: {"hits": {"hits": []}, "links": {}} if "records" in url else fake_get(url)
        with self.assertRaises(ValueError):
            fetch.fetch(empty)


class Build(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = Path(tempfile.mkdtemp()) / "site"
        build.build(DATA, cls.out)
        cls.index = (cls.out / "index.html").read_text()

    def test_every_work_is_in_the_page_for_search_engines(self):
        self.assertEqual(self.index.count('<article class="work"'), 4)
        self.assertIn('<a href="https://works.hcommons.org/records/aaaa1" target="_blank" rel="noopener" '
                      'data-goatcounter-click="library-open-work">Measuring love for ice cream', self.index)
        self.assertIn("Search all 4 works", self.index)

    def test_cards_carry_what_the_script_filters_on(self):
        m = re.search(r'<article class="work"([^>]*)><h3><a href="https://works.hcommons.org/records/aaaa2"', self.index)
        attrs = m.group(1)
        self.assertIn('data-cols="humetainstrumentlibrary stemedplus-data"', attrs)
        self.assertIn('data-file="1"', attrs)
        self.assertIn('data-kind="Other"', attrs)
        self.assertIn("instrument", attrs)

    def test_filters_list_what_exists(self):
        self.assertIn('<option value="Teaching material">Teaching material</option>', self.index)
        self.assertIn('<option value="2025">2025 or later</option>', self.index)
        self.assertIn('<option value="stemedplus-data">STEMEdplus Data</option>', self.index)

    def test_collection_pages(self):
        page = (self.out / "c" / "humetainstrumentlibrary" / "index.html").read_text()
        self.assertIn("<h1>HuMeta Instrument Library</h1>", page)
        self.assertIn("2 works", page)
        self.assertIn('href="https://stemedplus.github.io/stemed-start-here/add-a-work/?collection=humetainstrumentlibrary" '
                      'data-goatcounter-click="collection-add-humetainstrumentlibrary">Add your work to this collection', page)
        self.assertIn('href="../../c/stemedplus-data/"', page)  # chips link to other collection pages
        closed = (self.out / "c" / "cisgsnewsletters" / "index.html").read_text()
        self.assertIn("isn't taking new deposits", closed)
        self.assertIn("No works yet", closed)
        self.assertFalse((self.out / "collection.html").exists())

    def test_collections_list_for_add_a_work(self):
        # Only subcollections taking deposits, for the Add a Work helper's menu.
        cols = json.loads((self.out / "collections.json").read_text())
        self.assertIn({"slug": "humetainstrumentlibrary", "title": "HuMeta Instrument Library"}, cols)
        self.assertNotIn("cisgsnewsletters", [c["slug"] for c in cols])

    def test_feed_newest_first(self):
        feed = (self.out / "feed.xml").read_text()
        titles = re.findall(r"<item><title>([^<]+)</title>", feed)
        self.assertEqual(titles, ["Measuring love for ice cream", "Love for Ice Cream Inventory", "Teaching with sundaes",
                                  "Teaching with sundaes"])
        self.assertIn("<pubDate>Fri, 18 Dec 2026 00:00:00 +0000</pubDate>", feed)

    def test_page_never_sends_people_to_works_except_for_a_work(self):
        visible = re.sub(r"<[^>]+>", " ", re.sub(r'<footer class="sp-footer">.*?</footer>', "", self.index, flags=re.S))
        self.assertNotIn("Knowledge Commons Works", visible)


class Showcase(unittest.TestCase):
    def test_most_works_first_unless_named(self):
        self.assertEqual([c["slug"] for c in build.featured(DATA, {"featured": [], "how_many": 6})],
                         ["humetainstrumentlibrary", "stemedplus-data"])  # empty CISGS left out
        self.assertEqual([c["slug"] for c in build.featured(DATA, {"featured": ["stemedplus-data", "nope"]})],
                         ["stemedplus-data"])

    def test_card(self):
        c = dict(next(x for x in DATA["collections"] if x["slug"] == "humetainstrumentlibrary"), logo="humetainstrumentlibrary.png")
        html = build.showcase_card(c, DATA, "")
        self.assertIn('<img src="logos/humetainstrumentlibrary.png"', html)
        self.assertIn('<h3><a href="c/humetainstrumentlibrary/">HuMeta Instrument Library</a></h3>', html)
        self.assertIn("2 works", html)
        self.assertIn('Newest: <a href="https://works.hcommons.org/records/aaaa1"', html)
        self.assertIn("https://stemedplus.github.io/stemed-start-here/add-a-work/?collection=humetainstrumentlibrary", html)
        plain = build.showcase_card(dict(c, logo=""), DATA, "")
        self.assertIn('<span class="mono" aria-hidden="true">HI</span>', plain)

    def test_logos_saved_when_there_is_one(self):
        data = json.loads(json.dumps(DATA))
        data["collections"][1]["logo_url"] = "https://works.hcommons.org/api/communities/s2/logo"
        data["collections"][2]["logo_url"] = "https://works.hcommons.org/api/communities/s3/logo"

        def get_bytes(url):
            if "s3" in url:
                raise OSError("404")
            return "image/png", b"PNG"
        with tempfile.TemporaryDirectory() as d:
            fetch.logos(data, Path(d), get_bytes)
            self.assertEqual((Path(d) / "humetainstrumentlibrary.png").read_bytes(), b"PNG")
            self.assertEqual(data["collections"][1]["logo"], "humetainstrumentlibrary.png")
            self.assertNotIn("logo", data["collections"][2])

    def test_index_shows_the_cards(self):
        with tempfile.TemporaryDirectory() as d:
            build.build(DATA, Path(d) / "s")
            page = (Path(d) / "s" / "index.html").read_text()
        self.assertIn("Featured collections", page)
        self.assertEqual(page.count('<article class="show">'), 2)


class AskForSubcollection(unittest.TestCase):
    def test_library_page_offers_a_subcollection(self):
        page = (Path(__file__).resolve().parent.parent / "site" / "index.html").read_text()
        self.assertIn("Want a subcollection for your group or project?", page)
        self.assertIn('href="https://stemedplus.org/contact-us/" data-goatcounter-click="library-ask-subcollection"', page)


if __name__ == "__main__":
    unittest.main()
