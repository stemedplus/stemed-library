"""The page can be shown inside a stemedplus.org page (an iframe) with ?embed=1: see site/embed.js."""

import re
import unittest
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"


class Embed(unittest.TestCase):
    def test_pages_load_the_embed_script_in_their_head(self):
        for page in SITE.glob("*.html"):
            head = page.read_text().split("</head>")[0]
            self.assertRegex(head, r'<script src="(\.\./\.\./)?embed\.js" data-page="\w+"></script>', page.name)

    def test_script_does_nothing_without_embed_and_tells_its_height(self):
        js = (SITE / "embed.js").read_text()
        self.assertIn("if (params.get('embed') !== '1') return;", js)
        self.assertIn("type: 'stemedplus-height'", js)
        self.assertIn(".sp-embedded .sp-bar, .sp-embedded .sp-footer", js)


if __name__ == "__main__":
    unittest.main()
