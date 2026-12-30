"""Exercise release state changes in isolation, using only invented articles."""
import json
import re
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree

from _sitegen.build import BASE, RESEARCH, SOURCE, build, render


def sample(slug, day):
    return {"slug": slug, "date": f"2025-03-{day:02}", "title": f"Example & {day}",
            "topic": "Systems", "description": f"An example for day {day}.",
            "html": f'<p>Example number {day}.</p><h2>Sources</h2><p><a href="{RESEARCH}">Study</a></p>'}


def settings(*notes, signup=None):
    return {"approved_notes": list(notes), "signup_url": signup}


class BuildTests(unittest.TestCase):
    def test_committed_files_match_sources(self):
        config = json.loads((SOURCE / "publishing.json").read_text(encoding="utf-8"))
        for path, content in render(config).items():
            with self.subTest(path=path):
                self.assertEqual((SOURCE.parent / path).read_text(encoding="utf-8"), content)

    def test_same_day_notes_keep_editorial_order_and_link_to_each_other(self):
        first = sample("zulu", 1)
        second = dict(sample("alpha", 2), date=first["date"])
        pages = render(settings(first, second))
        cards = r'<a class="feature" href="/notes/([^/]+)/">'
        self.assertEqual(re.findall(cards, pages["index.html"]), ["zulu"])
        self.assertEqual(re.findall(cards, pages["notes/index.html"]), ["zulu", "alpha"])
        for note, other in ((first, second), (second, first)):
            article = pages[f"notes/{note['slug']}/index.html"]
            self.assertIn(note["html"], article)
            self.assertNotIn(other["html"], article)
            self.assertEqual(re.findall(cards, article), [other["slug"]])

    def test_release_and_retirement(self):
        one, two = sample("first", 1), sample("second", 2)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for items in ([], [one], [one, two], [two], []):
                with self.subTest(items=len(items)):
                    build(root, settings(*items))
                    home = (root / "index.html").read_text()
                    listing = (root / "notes/index.html").read_text()
                    articles = list((root / "notes").glob("*/index.html"))
                    self.assertEqual({f.parent.name for f in articles}, {n["slug"] for n in items})
                    self.assertEqual("noindex" in listing, not items)
                    self.assertEqual("Featured research" in home, not items)
                    self.assertEqual('href="/notes/"' in home, bool(items))
                    self.assertNotIn("Subscribe", home)
                    sitemap = ElementTree.parse(root / "sitemap.xml")
                    urls = [e.text for e in sitemap.findall(".//{*}loc")]
                    self.assertEqual(BASE + "/notes/" in urls, bool(items))
                    self.assertEqual(len(urls), 3 + bool(items) + len(items))
                    for f in articles:
                        text = f.read_text()
                        self.assertEqual("Read next" in text, len(items) > 1)
                        self.assertIn('rel="author"', text)
                        schema = json.loads(text.split('type="application/ld+json">')[1].split("</script>")[0])
                        self.assertEqual(schema["@type"], "Article")
                        self.assertEqual(schema["author"]["@id"], BASE + "/#person")
                        self.assertIn(schema["datePublished"], text)
                        path = f"/notes/{f.parent.name}/"
                        self.assertIn(BASE + path, urls)
                        self.assertIn(path, listing)
                    if items:
                        self.assertIn(f'href="/notes/{items[-1]["slug"]}/"', home)
                    if len(items) == 2:
                        self.assertLess(listing.index("Example &amp; 2"), listing.index("Example &amp; 1"))

    def test_note_preview_tracks_headline_without_changing_permalink(self):
        note = dict(sample("case", 1), title='What "A" & B Mean')

        def preview(**changes):
            page = render(settings(dict(note, **changes)))["notes/case/index.html"]
            self.assertIn(f'rel="canonical" href="{BASE}/notes/case/"', page)
            return re.search(r'property="og:image" content="([^"]+)"', page)[1]

        image = preview()
        self.assertIn("/images/share-note-case-", image)
        self.assertEqual(preview(html="<p>Edited copy.</p>"), image)
        self.assertNotEqual(preview(title="A different title"), image)
        self.assertNotEqual(preview(topic="Design"), image)
        self.assertNotEqual(preview(card_emphasis="B Mean"), image)
        with self.assertRaisesRegex(ValueError, "emphasis"):
            preview(card_emphasis="Unrelated text")
        markup = render(settings(note))["notes/case/index.html"]
        self.assertIn('property="og:image:alt" content="What &quot;A&quot; &amp; B Mean', markup)

    def test_visible_publication_dates(self):
        def dates(page):
            return re.findall(r'<time datetime="([^"]+)">([^<]+)</time>', page)

        first = ("2025-03-01", "1 March 2025")
        second = ("2025-12-28", "28 December 2025")
        pages = render(settings(sample("one", 1), dict(sample("two", 2), date=second[0])))
        self.assertEqual(dates(pages["index.html"]), [second])
        self.assertEqual(dates(pages["notes/index.html"]), [second, first])
        self.assertEqual(dates(pages["notes/one/index.html"]), [first, second])
        self.assertEqual(dates(pages["notes/two/index.html"]), [second, first])
        empty = render(settings())
        for page in ("index.html", "notes/index.html", "notes/ai-agency-operating-model.html"):
            self.assertNotIn("<time", empty[page])

    def test_newsletter_opt_in(self):
        url = "https://example.org/signup?a=1&b=2"
        result = render(settings(sample("first", 1), signup=url))
        for page in ("notes/first/index.html", "notes/index.html", "index.html"):
            self.assertIn("Subscribe to SF Signals", result[page])
            self.assertIn('href="https://example.org/signup?a=1&amp;b=2"', result[page])
            self.assertNotIn("<form", result[page])

    def test_signals_link_is_independent_of_note_publication(self):
        signup = "https://sfsignals.com/"
        for notes in ([], [sample("one", 1), sample("two", 2)]):
            pages = render(settings(*notes, signup=signup))
            self.assertEqual("Featured research" in pages["index.html"], not notes)
            self.assertEqual('href="/notes/"' in pages["index.html"], bool(notes))
            for path, html in pages.items():
                if not path.endswith(".html"):
                    continue
                with self.subTest(path=path, count=len(notes)):
                    self.assertEqual(html.count(f'class="signals" href="{signup}"'), 1)
                    self.assertEqual(html.count("Subscribe to SF Signals"), int("noindex" not in html))
                    self.assertNotIn("<form", html)
                    self.assertNotIn("kit.com/", html)

    def test_invalid_publication_fails_before_writing(self):
        n = sample("first", 1)
        for config in [settings(n, n), settings(signup="http://example.org"),
                       settings(dict(n, slug="../outside")), settings(dict(n, html="")),
                       settings(dict(n, date="9999-12-01")), settings(dict(n, date="20250101")),
                       settings(signup="https://example.org:invalid/"), settings(signup="https://ex ample.org")]:
            with self.subTest(config=config), self.assertRaises(ValueError):
                render(config)

    def test_unrelated_pages_are_not_deleted(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            build(root, settings(sample("original", 1)))
            before = (root / "index.html").read_bytes()
            unknown = root / "notes/legacy/index.html"
            unknown.parent.mkdir(parents=True)
            unknown.write_text("Existing page")
            with self.assertRaises(ValueError):
                build(root, settings())
            with self.assertRaises(ValueError):
                build(root, settings(sample("legacy", 2)))
            self.assertEqual(unknown.read_text(), "Existing page")
            self.assertTrue((root / "notes/original/index.html").exists())
            self.assertEqual((root / "index.html").read_bytes(), before)

    def test_stable_content(self):
        result = render(settings())
        for name in ("Angels Bay Tech", "TitanOne", "CheckIA", "ReadyPark", 'href="https://nodina.com/en/"'):
            self.assertIn(name, result["companies-projects.html"])
        self.assertIn('href="/papers-awards.html#papers-h"', result["index.html"])
        self.assertIn('id="parking"', result["papers-awards.html"])
        self.assertIn("Published 1 May 2026", result["papers-awards.html"])
        self.assertIn("Unfinished preview", result["notes/ai-agency-operating-model.html"])
        for path, html in result.items():
            if path.endswith(".html"):
                self.assertIn('href="/#contact"', html)
                self.assertIn("Skip to content", html)
                self.assertNotIn("Private draft", html)
                self.assertNotIn("SF Signals", html)
                self.assertNotIn("MIN READ", html)
                self.assertNotIn("Substack", html)
