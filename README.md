# Jean-David Collard · jdcollard.com

Revue is a static English site. The checked-in HTML at the repository root is ready for the existing GitHub Pages host. No JavaScript, database, build service, analytics or remote font provider is needed. Leave `CNAME` unchanged.

## Edit and check

Use Python 3.9 or later and its standard library. Run these commands from the repository root.

```sh
python3 -B _sitegen/build.py
python3 -B -m unittest discover -s tests -p 'test_*.py'
git diff --check HEAD
```

The layout, menu, footer and metadata are shared. Edit `_sitegen/layout.html`, the page templates in that directory, the publication data or `css/revue.css`. The paper list lives in `_sitegen/build.py`. Regenerate and review both sources and output together. The tests compare the committed output to a clean render. A manual change to a generated page will be lost on rebuild.

Pages preserves the existing root, `/companies-projects.html`, `/papers-awards.html`, `/notes/` and the nested preview URL. The Jekyll exclusions in `_config.yml` keep tools and tests out of the web tree. Keep the static HTML files free of YAML front matter. The local typefaces and their licenses are under `fonts/`. The share cards in `images/share-*.png` are 1200 × 630.

## Publishable content

This is a public repository. Keep drafts and working documents elsewhere, including on branches. Add a note to `approved_notes` in `_sitegen/publishing.json` only after the author approves its exact public text. Each object requires the following fields.

| Field | Value |
| --- | --- |
| `slug` | Unique lowercase English words joined by hyphens, stable once shared |
| `date` | Actual date of publication, YYYY-MM-DD. Shown in English on the homepage, in Notes, in the byline and in Read next |
| `title`, `topic`, `description` | Plain text for readers and search previews |
| `html` | Reviewed, trusted article body with paragraphs, h2 headings and descriptive source links. No h1, scripts, IDs reserved by the layout or forms. |

The generator takes the newest date first with input order as the tiebreaker. It generates `/notes/<slug>/`, its byline, Article metadata and a link to another published note when available. With no approved notes, the homepage features a published study. The empty list is available by direct URL with noindex. The first release adds Notes to the menu, homepage and sitemap. Removing an entry retires the corresponding generated page, so check inbound links before changing the list or any slug. Tests use synthetic content only in temporary directories.

The legacy preview and custom 404 remain out of the sitemap and crawlable with noindex. Robots rules allow retrieval by default. No training-specific policy is imposed.

### Article link previews

Only the Notes listing uses `share-notes.png`. Each article has a 1200 × 630 PNG with its full headline, byline and topic. LinkedIn, X and Article structured data reference the same file. Optionally set `card_emphasis` to the exact final words of the title to start a second line in blue italics. The HTML headline stays unchanged.

When a new or revised note needs a card, run `python3 -B _sitegen/build.py --cards` from the root with Node.js, Playwright and its Chromium installed locally. To use an existing compatible Chromium executable, set `CHROMIUM_PATH`. The renderer uses the local fonts offline. Run `node --test tests/cards.test.cjs` to exercise the renderer. Ordinary builds and the Python suite still need only Python. Changes to the title, topic, emphasis, fonts or card template give the image a new URL. Commit the new PNG alongside the generated article.

Check both lines at feed width and at 320 px. Confirm the full title is visible, the signature is secondary and each note has a distinct image URL. After release, re-inspect the article URL in LinkedIn Post Inspector to refresh a cached preview.

## SF Signals

The menu links to [SF Signals](https://sfsignals.com/), where readers can choose English or French and open the appropriate Kit form. The home, Research, Work and published Notes pages also include one invitation each. The navigation link remains available when the notes list is empty. The site does not collect email addresses. Set `signup_url` to null to hide these links if the destination becomes unavailable. Verify both language routes and the privacy links before changing the approved URL.

## How to test

Serve the repository root locally with `python3 -m http.server 8000 --bind 127.0.0.1` or use a local Pages-compatible preview. At 375 and 1440 pixels, test skip navigation and the mobile menu with the keyboard, then check headings at 200% zoom. Open the featured note, follow Read next when another note is available, then use All notes to check the list and dates. With no notes, check the featured study instead. Open the study and its paper via Research, expand Work entries and follow Contact. Verify direct access to `/notes/` and `/notes/ai-agency-operating-model.html`. The basic Python server uses its own error body, so open `/404.html` explicitly. On a Pages host, verify a missing nested path returns HTTP 404 with the custom design. Check social previews, source and sitemap against the final canonical URLs after a separately approved release.
