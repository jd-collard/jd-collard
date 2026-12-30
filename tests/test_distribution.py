"""Check the files the Pages host serves, including non-Python build inputs."""

import json
import re
import struct
import unittest
from pathlib import Path

from _sitegen.build import render

ROOT = Path(__file__).resolve().parents[1]


class DistributionTests(unittest.TestCase):
    def test_bookmarked_pages_retain_their_landmarks(self):
        for name, ids in {
            "index.html": ("about-title", "links-title", "checkia-title", "tech-title"),
            "papers-awards.html": ("papers-h", "awards-h"),
            "companies-projects.html": ("co-h", "pr-h"),
            "notes/index.html": ("main", "contact"),
            "notes/ai-agency-operating-model.html": ("main", "contact"),
        }.items():
            html = (ROOT / name).read_text(encoding="utf-8")
            for anchor in ids:
                self.assertIn(f'id="{anchor}"', html)

    def test_published_note_permalinks(self):
        for filename, title in {
            "notes/own-your-intelligence/index.html": "Rent Your Models. Own Your Intelligence.",
            "notes/persistent-ai-agents/index.html": "The Rise of Persistent AI Agents",
        }.items():
            with self.subTest(filename=filename):
                page = (ROOT / filename).read_text(encoding="utf-8")
                self.assertIn(f"<h1>{title}</h1>", page)
                self.assertIn('rel="author">Jean-David Collard, PhD</a>', page)
                self.assertIn('<time datetime="2026-12-30">30 December 2026</time>',
                              page.split('<div class="reading">')[0])

    def test_error_page_at_arbitrary_depth(self):
        error = (ROOT / "404.html").read_text(encoding="utf-8")
        self.assertIn("Page not found", error)
        self.assertIn('href="/css/revue.css"', error)
        self.assertIn('href="/"', error)
        for link in re.findall(r'(?:href|src)="(.*?)"', error):
            self.assertTrue(link.startswith(("/", "#", "https:", "mailto:")), link)

    def test_pages_excludes_internal_files(self):
        config = (ROOT / "_config.yml").read_text(encoding="utf-8")
        self.assertIn("exclude:\n", config)
        for item in ("_sitegen", "tests", "AGENTS.md", "README.md"):
            self.assertIn("  - " + item, config.splitlines())
        self.assertEqual((ROOT / "CNAME").read_text().strip(), "www.jdcollard.com")

    def test_page_templates_and_shared_navigation(self):
        settings = json.loads((ROOT / "_sitegen/publishing.json").read_text(encoding="utf-8"))
        generated = render(settings)
        layout = (ROOT / "_sitegen/layout.html").read_text(encoding="utf-8")
        self.assertIn('<nav class="toplinks"', layout)
        self.assertIn("$links", layout)
        for template, page in (("_sitegen/home.html", "index.html"),
                               ("_sitegen/research.html", "papers-awards.html"),
                               ("_sitegen/work.html", "companies-projects.html")):
            markup = (ROOT / template).read_text(encoding="utf-8")
            self.assertNotIn("<nav", markup)
            heading = re.search("<h1.*?</h1>", markup)[0]
            self.assertIn(heading, generated[page])
        for page, markup in generated.items():
            if page.endswith(".html"):
                self.assertNotRegex(markup, r"\$[a-z_]{3,}\b")
                menus = re.findall(r'<nav [^>]+>(.*?)</nav>', markup)
                self.assertEqual(len(menus), 2)
                self.assertEqual(menus[0], menus[1])
                self.assertEqual('href="/notes/"' in menus[0], bool(settings["approved_notes"]))

    def test_local_typography_and_images(self):
        styles = (ROOT / "css/revue.css").read_text(encoding="utf-8")
        licenses = (ROOT / "fonts/OFL.txt").read_text(encoding="utf-8")
        self.assertNotIn("@import", styles)
        self.assertNotIn("https:", styles)
        faces = re.findall(r"url\(/(fonts/[^)]+\.woff2)\)", styles)
        self.assertEqual(len(set(faces)), 4)
        for face in faces:
            self.assertEqual((ROOT / face).read_bytes()[:4], b"wOF2")
        for attribution in ("DM Sans", "Newsreader", "IBM Corp."):
            self.assertIn(attribution, licenses)
        self.assertIn(":focus-visible", styles)
        self.assertIn("prefers-reduced-motion", styles)
        portrait = (ROOT / "images/jdc-pro.webp").read_bytes()
        self.assertEqual(portrait[8:12], b"WEBP")
        for kind in ("home", "work", "research", "notes"):
            data = (ROOT / f"images/share-{kind}.png").read_bytes()
            self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(struct.unpack(">II", data[16:24]), (1200, 630))
