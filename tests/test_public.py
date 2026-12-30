"""Offline checks for the HTML and discovery files served from the repository root."""

import hashlib
import json
import struct
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
from urllib.robotparser import RobotFileParser
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://www.jdcollard.com"
CORE = {"/", "/companies-projects.html", "/papers-awards.html"}
EXCLUDED = {"/404.html", "/notes/ai-agency-operating-model.html"}


def html_path(path):
    file = ROOT / path.lstrip("/")
    return file / "index.html" if path.endswith("/") else file


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.source = html_path(path).read_text(encoding="utf-8")
        self.tags = []
        self.title = ""
        self.scripts = []
        self.current = None
        self.feed(self.source)
        self.close()
        self.meta = {a.get("property", a.get("name")): a.get("content")
                     for tag, a in self.tags if tag == "meta"}
        self.ids = [a["id"] for _, a in self.tags if "id" in a]

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
        self.current = tag
        if tag == "script":
            self.scripts.append("")

    def handle_data(self, data):
        if self.current == "title":
            self.title += data
        elif self.current == "script":
            self.scripts[-1] += data

    def handle_endtag(self, tag):
        self.current = None


class PublicSite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.articles = {"/" + p.parent.relative_to(ROOT).as_posix() + "/"
                        for p in (ROOT / "notes").glob("*/index.html")}
        cls.indexed = CORE | cls.articles | ({"/notes/"} if cls.articles else set())
        cls.pages = {p: Page(p) for p in cls.indexed | EXCLUDED | {"/notes/"}}

    def test_sitemap_and_crawlers(self):
        tree = ElementTree.parse(ROOT / "sitemap.xml")
        urls = tree.findall("{http://www.sitemaps.org/schemas/sitemap/0.9}url/"
                            "{http://www.sitemaps.org/schemas/sitemap/0.9}loc")
        self.assertCountEqual([loc.text for loc in urls], [SITE + p for p in self.indexed])
        lines = (ROOT / "robots.txt").read_text(encoding="utf-8").splitlines()
        self.assertIn("Sitemap: " + SITE + "/sitemap.xml", lines)
        robots = RobotFileParser()
        robots.parse(lines)
        for bot in ("Googlebot", "OAI-SearchBot", "ChatGPT-User", "Claude-SearchBot", "Claude-User"):
            for path in self.pages:  # noindex pages must also be crawlable.
                self.assertTrue(robots.can_fetch(bot, SITE + path), (bot, path))

    def test_pages(self):
        for path, page in self.pages.items():
            with self.subTest(path=path):
                self.assertIn(("html", "en"), [(t, a.get("lang")) for t, a in page.tags])
                self.assertEqual(sum(tag == "h1" for tag, _ in page.tags), 1)
                self.assertEqual(len(page.ids), len(set(page.ids)))
                self.assertNotRegex(page.source.lower(), r"posthaven|blog\.jdcollard\.com|lorem ipsum|"
                                                       r">\s*(?:placeholder|tbd)\s*<|data-launch|run simulation")
                self.assertFalse(any(t in {"canvas", "figure", "figcaption"} for t, _ in page.tags))
                for tag, attrs in page.tags:
                    if tag == "script":
                        self.assertEqual(attrs.get("type"), "application/ld+json")
                        self.assertNotIn("src", attrs)
                for data in page.scripts:
                    json.loads(data)
                noindex = "noindex" in page.meta.get("robots", "").lower()
                self.assertEqual(noindex, path not in self.indexed)

    def test_internal_links(self):
        for path, page in self.pages.items():
            for tag, attrs in page.tags:
                for key in ("href", "src"):
                    if key not in attrs:
                        continue
                    value = attrs[key]
                    with self.subTest(page=path, tag=tag, link=value):
                        self.assertTrue(value and value.strip() and value != "#")
                        url = urlsplit(value)
                        if url.scheme == "mailto" or (url.netloc and url.netloc != urlsplit(SITE).netloc):
                            continue
                        self.assertTrue(value.startswith(("/", "#", SITE + "/")), "Use a root-relative or absolute URL")
                        target = unquote(url.path) or path
                        self.assertTrue(html_path(target).is_file(), target)
                        if url.fragment:
                            self.assertIn(unquote(url.fragment), self.pages[target].ids)

    def test_canonical_and_social_metadata(self):
        for path in self.indexed:
            with self.subTest(path=path):
                page = self.pages[path]
                meta = page.meta
                canonical = [a["href"] for t, a in page.tags if t == "link" and a.get("rel") == "canonical"]
                self.assertEqual(canonical, [SITE + path])
                self.assertEqual(meta["og:url"], SITE + path)
                self.assertTrue(page.title.strip() and meta["description"].strip())
                self.assertIn(meta["twitter:card"], {"summary", "summary_large_image"})
                for prop in ("og", "twitter"):
                    self.assertEqual(meta[prop + ":title"], page.title.strip())
                    self.assertEqual(meta[prop + ":description"], meta["description"])
                    self.assertEqual(meta[prop + ":image"], meta["og:image"])
                self.assertTrue(meta["og:image"].startswith(SITE + "/"))
                self.assertTrue(html_path(urlsplit(meta["og:image"]).path).is_file())
        for field in ("og:title", "og:description"):
            self.assertEqual(len({self.pages[p].meta[field] for p in self.indexed}), len(self.indexed))

    def test_articles_share_their_own_title_cards(self):
        if self.articles:
            listing = self.pages["/notes/"].meta
            self.assertEqual(listing["og:image"], SITE + "/images/share-notes.png")
        generic = html_path("/images/share-notes.png").read_bytes()
        images = {hashlib.sha256(generic).digest()}
        for path in self.articles:
            with self.subTest(path=path):
                page = self.pages[path]
                article = json.loads(page.scripts[0])
                image = page.meta["og:image"]
                self.assertEqual(article["image"], image)
                self.assertEqual(page.meta["twitter:image"], image)
                self.assertEqual(page.meta["og:image:alt"], page.meta["twitter:image:alt"])
                self.assertIn(article["headline"], page.meta["og:image:alt"])
                self.assertIn("/images/share-note-" + path.split("/")[2] + "-", image)
                data = html_path(urlsplit(image).path).read_bytes()
                self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
                self.assertEqual(struct.unpack(">II", data[16:24]), (1200, 630))
                digest = hashlib.sha256(data).digest()
                self.assertNotIn(digest, images)
                images.add(digest)

    def test_profile(self):
        nodes = []
        for script in self.pages["/"].scripts:
            data = json.loads(script)
            nodes.extend(data if isinstance(data, list) else data.get("@graph", [data]))
        profile = next(n for n in nodes if n.get("@type") == "ProfilePage")
        person = profile["mainEntity"]
        self.assertEqual(person["@id"], SITE + "/#person")
        if "@type" not in person:
            person = next(n for n in nodes if n.get("@id") == person["@id"])
        self.assertEqual(person["@type"], "Person")
        self.assertEqual(person["name"], "Jean-David Collard")
